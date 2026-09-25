# External signed ingress complete implementation plan

> **For agentic workers:** superpowers:subagent-driven-development. ROOT alone edits/runs Python; agents independently review source. Existing worktree and no-Git rules supersede normal commit steps.

**Goal:** All15 original definitions/27 cases migrated, including real signed receive flow, stop delivery/retry and clock-sensitive consent.
**Architecture:** Same accepted guest_identity_base and sole custody. Fifteen single tracked exercises, canonical SQL, real untouched helper/service paths. Only intentional setup differences: same-clock keyword adapter and omission of impossible missing-device FKsession with added real precondition assertions.
**Tech Stack:** Existing pytest/SQLCipher/Ed25519/HMAC/queue and production collaborators.

## Constraints

See guest-external-device-plan.md for complete design and bounds. No production/fixture behavior change, new ownership, network or robot. ROOT180s/512MiB/nativealone/existingvenv/no bytecode/cache. All source baseline59,714chars captured beforeedit. Replace through next ANY top-level declaration orEOF. Preserve original helper bytes. No whole mixedlegacy module.

## Tasks

- [x] Device2: actual original-FK RED5b14a1(1pass1fail), corrected2 GREENd3fec4.
- [x] Clock2: no-adapter RED766d09(2TypeError), same-clock adapterGREEN9b8936.
- [x] Apply remaining12 complete definitions below after ROOTfullsource review and independent grouped source reviews. No helper mutation.
- [x] Run original signed-positive exactnode first, then finite all15 definitions(27expandedcases), under bounded supervisor and unique scratch.
- [x] Independently audit all applied original assertions/helperpreservation and repository references. Retire shared helper only if separate retirement review proves no remaining source callers; retain imports stillusedelsewhere.
- [x] Ruff/format on changed testfiles, full-source reconstruction, priorpin preservation.
- [x] Final exact27 + previous37=64distinct on finalsource, not additive with preliminaryruns.
- [x] Report actual results/errors/limits, updatecheckpoint; fullgoal remainsactive.

## Complete final replacements

### 1. test_core_session_signed_reachy_presentation_persists_and_enables_one_challenge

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

### 2. test_core_session_rechecks_signed_event_freshness_after_key_resolution_delay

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

### 3. test_core_session_signed_presentation_rejects_forward_sequence_gap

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

### 4. test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        wake = _wake_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        stop = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=2,
            occurred_at=now,
        )
        for event in (wake, stop):
            with pytest.raises(PermissionError, match="unsupported_verified_reachy_event"):
                await _persist_verified_event_via_core_session(
                    uow_factory=uow_factory,
                    household_id=household_id,
                    device_id=device_id,
                    signing_key=signing_key,
                    event=event,
                    now=now,
                    expect_closed=False,
                )

        def read_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            return receipt_count, last_sequence

        receipt_count, last_sequence = await _canonical_sql(uow_factory, read_state)
        assert receipt_count == 0
        assert last_sequence == 0

    await _canonical_await(uow_factory, exercise())
```

### 5. test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        wake = _wake_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )

        with pytest.raises(PermissionError, match="unsupported_verified_reachy_event"):
            await _persist_verified_event_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                event=wake,
                now=now,
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            return receipt_count, last_sequence

        receipt_count, last_sequence = await _canonical_sql(uow_factory, read_state)
        assert receipt_count == 0
        assert last_sequence == 0

    await _canonical_await(uow_factory, exercise())
```

### 6. test_core_session_signed_stop_event_persists_and_emits_stop_signal

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_stop_event_persists_and_emits_stop_signal(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )

        handler = await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=event,
            now=now,
            stop_input=stop_input,
        )

        signal = await _receive_stop_signal(stop_input)
        assert signal == StopSignal(
            signal_id=event.event_id,
            source="physical_input",
            occurred_at=now,
        )
        assert handler.control_calls == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            event_type = connection.exec_driver_sql(
                "SELECT event_type FROM event_receipts WHERE id=?",
                (str(event.event_id),),
            ).scalar_one()
            return last_sequence, event_type

        last_sequence, event_type = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 1
        assert event_type == EventType.STOP_REQUESTED.value

    await _canonical_await(uow_factory, exercise())
```

### 7. test_core_session_signed_stop_replay_does_not_emit_duplicate_signal

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_stop_replay_does_not_emit_duplicate_signal(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=event,
            now=now,
            stop_input=stop_input,
        )
        await _receive_stop_signal(stop_input)

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_verified_event_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                event=event,
                now=now,
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            return last_sequence, receipt_count

        last_sequence, receipt_count = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 1
        assert receipt_count == 1

    await _canonical_await(uow_factory, exercise())
```

### 8. test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ("malformed", "bad_signature", "wrong_inner_device"))
async def test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry(
    lockout_case: SimpleNamespace,
    mutation: str,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    turn_id = uuid4()
    now = case.clock.now()
    stop_input = _new_reachy_stop_input()

    async def exercise() -> None:
        def seed_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )

        await _canonical_sql(uow_factory, seed_context, commit=True)
        event = _stop_event(
            household_id=household_id,
            device_id=device_id if mutation != "wrong_inner_device" else uuid4(),
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        if mutation == "malformed":
            payload = b'{"not":"a signed event"}'
        else:
            signed = sign_envelope(
                signing_key,
                _REACHY_SIGNING_KEY_ID,
                _REACHY_HMAC_ROOT,
                event,
            )
            if mutation == "bad_signature":
                signed = signed.model_copy(
                    update={"signature_b64": base64.b64encode(b"\x00" * 64).decode("ascii")}
                )
            payload = canonical_bytes(signed)

        with pytest.raises((PermissionError, ValueError)):
            await _receive_signed_event_frame(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                now=now,
                raw_frame=_outer_event_frame(
                    signing_key=signing_key,
                    sequence=1,
                    correlation_id=event.correlation_id,
                    payload=payload,
                ),
                stop_input=stop_input,
                expect_closed=False,
            )

        assert _pending_stop_signal_count(stop_input) == 0

        def read_state(connection):
            last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            return last_sequence, receipt_count

        last_sequence, receipt_count = await _canonical_sql(uow_factory, read_state)
        assert last_sequence == 0
        assert receipt_count == 0

        retry = _stop_event(
            household_id=household_id,
            device_id=device_id,
            turn_id=turn_id,
            device_sequence=1,
            occurred_at=now,
        )
        await _persist_verified_event_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            signing_key=signing_key,
            event=retry,
            now=now,
            stop_input=stop_input,
        )
        signal = await _receive_stop_signal(stop_input)
        assert signal.signal_id == retry.event_id

    await _canonical_await(uow_factory, exercise())
```

### 9. test_core_session_signed_presentations_are_decided_per_live_purpose_challenge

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

### 10. test_guest_cloud_ceremony_rechecks_clock_after_delayed_response

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_guest_cloud_ceremony_rechecks_clock_after_delayed_response(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    responder_clock = SimpleNamespace(
        now=case.clock.now,
        advance=lambda *, seconds: case.clock.advance(seconds),
    )

    async def exercise():
        def seed_context(connection):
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

        await _canonical_sql(case.factory, seed_context, commit=True)
        await _persist_all_presentations_via_core_session(
            uow_factory=case.factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_ids=presentation_receipt_ids,
            disclosure_version=disclosure_version,
            now=now,
        )

        responder = _AdvancingChallengeResponder(responder_clock, (121,))
        with pytest.raises(ConsentDenied, match="active_guest_disclosure_challenge_required"):
            await case.services.guest_cloud_consents.accept_session_cloud(
                household_id,
                session_id,
                disclosure_version=disclosure_version,
                presenter=_PresentationSource(presentation_receipt_ids),
                responder=responder,
                now=now,
            )

        assert [challenge.purpose for challenge in responder.challenges] == ["cloud_stt"]

        def read_state(connection):
            challenges = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,state,issued_at FROM guest_disclosure_challenges"
                ).all()
            ]
            receipts = connection.exec_driver_sql(
                "SELECT count(*) FROM guest_session_consent_receipts"
            ).scalar_one()
            return challenges, receipts

        challenges, receipts = await _canonical_sql(case.factory, read_state)
        assert challenges == [
            {
                "purpose": "cloud_stt",
                "state": "open",
                "issued_at": utc_storage(now),
            }
        ]
        assert receipts == 0

    await _canonical_await(case.factory, exercise())
```

### 11. test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    responder_clock = SimpleNamespace(
        now=case.clock.now,
        advance=lambda *, seconds: case.clock.advance(seconds),
    )

    async def exercise():
        def seed_context(connection):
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

        await _canonical_sql(case.factory, seed_context, commit=True)
        await _persist_all_presentations_via_core_session(
            uow_factory=case.factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_ids=presentation_receipt_ids,
            disclosure_version=disclosure_version,
            now=now,
        )

        result = await case.services.guest_cloud_consents.accept_session_cloud(
            household_id,
            session_id,
            disclosure_version=disclosure_version,
            presenter=_PresentationSource(presentation_receipt_ids),
            responder=_AdvancingChallengeResponder(responder_clock, (31, 29, 0)),
            now=now,
        )

        assert tuple(challenge.issued_at for challenge in result.challenges) == (
            now,
            now + timedelta(seconds=31),
            now + timedelta(seconds=60),
        )
        assert tuple(receipt.issued_at for receipt in result.receipts) == (
            now + timedelta(seconds=31),
            now + timedelta(seconds=60),
            now + timedelta(seconds=60),
        )

    await _canonical_await(case.factory, exercise())
```

### 12. test_core_session_signed_presentation_rejects_forged_or_unbound_evidence_without_receipts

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

### 13. test_core_session_signed_presentation_rejects_missing_or_revoked_db_device

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("device_state", ("revoked", "missing"))
async def test_core_session_signed_presentation_rejects_missing_or_revoked_db_device(
    lockout_case: SimpleNamespace,
    device_state: str,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    assert case.identity.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            if device_state == "revoked":
                _insert_guest_device_context(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    now=now,
                    last_sequence=0,
                )
                connection.exec_driver_sql(
                    "UPDATE devices SET revoked_at=? WHERE id=?",
                    (utc_storage(now), str(device_id)),
                )
            else:
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES (?,?,?,?)",
                    (str(household_id), b"label", "Asia/Singapore", utc_storage(now)),
                )
            if device_state == "revoked":
                _insert_active_session(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    session_id=session_id,
                    now=now,
                )
            # No valid session can reference a missing device. The real sequence
            # store rejects that device before it can persist the signed event.

        await _canonical_sql(uow_factory, insert_context, commit=True)

        def read_preconditions(connection):
            foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
            device_count = connection.exec_driver_sql(
                "SELECT count(*) FROM devices WHERE id=?", (str(device_id),)
            ).scalar_one()
            session_count = connection.exec_driver_sql(
                "SELECT count(*) FROM sessions WHERE id=?", (str(session_id),)
            ).scalar_one()
            return foreign_keys, device_count, session_count

        foreign_keys, device_count, session_count = await _canonical_sql(
            uow_factory, read_preconditions
        )
        assert foreign_keys == 1
        assert (device_count, session_count) == (
            (1, 1) if device_state == "revoked" else (0, 0)
        )

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=uuid4(),
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )
        counts = await _canonical_sql(uow_factory, _receipt_counts)
        assert counts == (0, 0, 0)

    await _canonical_await(uow_factory, exercise())
```

### 14. test_core_session_signed_presentation_replay_rejects_outer_or_device_sequence_duplicates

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

### 15. test_signed_mid_sequence_failure_preserves_only_earlier_committed_purpose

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

## Exact finite selection

- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_reachy_presentation_persists_and_enables_one_challenge
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_rechecks_signed_event_freshness_after_key_resolution_delay
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_rejects_forward_sequence_gap
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_event_persists_and_emits_stop_signal
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_replay_does_not_emit_duplicate_signal
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentations_are_decided_per_live_purpose_challenge
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_guest_cloud_ceremony_rechecks_clock_after_delayed_response
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_rejects_forged_or_unbound_evidence_without_receipts
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_rejects_missing_or_revoked_db_device
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_replay_rejects_outer_or_device_sequence_duplicates
- tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_signed_mid_sequence_failure_preserves_only_earlier_committed_purpose

Use saved boundedBase followed by .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=uniquechildof/private/tmp/tuntun-external-ingress.bO6WU3 plus quoted exactnodes. ROOT controls include prior guestBatchFinalNodes; no additional legacy modules.

Self-review:15names unique, expected12single+3+10+2=27; all priororiginalpredicates retained except explicit impossible-session setupcorrection withstrongerFKon/count assertions. No newcases or helperduplicate. Complete code above; no unimplemented specification gap in this slice.
