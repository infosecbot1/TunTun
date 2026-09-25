# External Signed Stop Consumer Migration Implementation Plan

> **For ROOT:** source-only complete replacements below. ROOT alone applies Python/import changes and executes Python/import/static/native validation. No Git, native lifecycle, cleanup or quarantine operation is authorized by this artifact.

**Goal:** Migrate exactly five existing definitions / seven existing cases in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py` onto the verified `lockout_case[guest_identity_base]` owner, preserving signed ingress, sequence persistence, real stop signaling and retry semantics.

**Architecture:** Reuse the same accepted full identity composition/factory/clock/custody and original per-test synthetic household/device data. All real session/ingress/store operations and SQL run in one canonical tracked exercise per case. The actual queue-backed stop input remains real, and the accepted fixture alone finalizes native resources.

**Source baseline:** `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`, SHA-256 `1506ba8b5314d018f0b71d242192d31bfa1674b4121498fcad3dcdea64e04b67`.

## Scope, imports and helper boundary

- ROOT owns the shared import/plugin delta: ensure `SimpleNamespace`, `_canonical_await`, `_canonical_sql`, and availability of the `lockout_case` fixture using the existing plugin pattern. This document changes only the five complete definitions below; do not duplicate or rewrite shared imports here.
- The verified view provides `phase`, `identity`, `services`, `factory`, `keys`, `clock`, `custody`; it does not seed a SQL household or owner. Keep the original `_insert_guest_device_context` calls and fresh household/device/turn UUIDs. They are SQL test inputs, not new native resource owners.
- Do not modify, remove or rename any shared helper, including `_receive_signed_event_frame`, `_persist_verified_event_via_core_session`, key resolver/socket/no-generic-handler doubles, signing helpers, event constructors and the real stop-port helpers. Other external consumers still depend on them.
- No new engine/factory/fixture/lifecycle, raw engine access, local `aclose`, resource reopen, registration, production/authority behavior or new test case. No network/install/listener/installed database/credentials/native authentication/VPN/robot/manual cleanup/quarantine operation.
- All test times come from `case.clock.now()`. The unchanged fixed-time session helper internally uses its existing `_Clock(now)` when no explicit clock is supplied; these five original tests do not advance time. This preserves their original ingress-clock behavior and identical sampled time, not an ingress clock object-identity claim. No new test clock is introduced by these replacements.
- The scripted socket, TLS-peer/key resolver and seeded device remain explicit test inputs. Actual outer/inner signing, `CoreReachySession`, `ProductionReachySignedEventIngress`, `PersistentSequenceStore` and `ReachySignedStopInputPort` remain real. The source label `physical_input` is the original event field, not evidence of a physical robot action.

## Complete replacement definitions

Replace each entire named definition and its existing decorators, stopping at the next **any top-level declaration**, not only the next pytest decorator. Keep all interstitial helpers and other definitions unchanged. Every replacement has exactly one `_canonical_await` exercise.

### 1. Wake and stop without a stop sink fail closed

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

### 2. Wake with a stop sink still emits nothing and preserves sequence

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

### 3. Valid signed stop persists before the actual signal is received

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

### 4. Replay after consuming the first signal emits no duplicate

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

### 5. Invalid input preserves sequence and allows the original successful retry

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

## ROOT-only verification and independent review

- [ ] Preserve the exact pre-edit module and review all five replacement bodies against it. The unchanged parameter tuple is `("malformed", "bad_signature", "wrong_inner_device")`; expected cardinality is **1 + 1 + 1 + 1 + 3 = 7**. Two-event iteration inside the first case is not an added pytest matrix.
- [ ] Apply only these definitions plus ROOT's separately coordinated import/plugin changes. Stop each replacement at the next any top-level declaration. Preserve all shared helpers and all other external consumers.
- [ ] Execute only the five exact nodes below under ROOT's existing bounded native-alone accepted supervisor (180 seconds / 512 MiB). Do not run the full module, legacy owners or another engine lifecycle.

```text
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_event_persists_and_emits_stop_signal
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_replay_does_not_emit_duplicate_signal
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry
```

- [ ] Independently review resulting source, exact count, preserved helper bytes and final source pins; run focused statics/format and record actual terminal evidence separately. Existing source proposal does not assert RED/GREEN or native release success.

## Preservation and worker self-review

The first case retains both actual verified-but-unsupported events, in original wake sequence-1 then stop sequence-2 order, no stop sink, exact public denial, zero event receipts and unchanged device sequence zero. `_NoGenericHandler` and `_NoGenericDuplexState` remain unchanged failure tripwires; no raw handler success is introduced.

The wake-with-sink case retains the actual stop input but still requires no signal, no receipt and no sequence advancement. Positive stop retains exact `StopSignal` equality, zero generic control calls, persisted sequence one and the STOP_REQUESTED receipt type. Replay still consumes the first real signal before replay, requires `replayed device sequence`, then no pending signal and exactly one receipt/sequence one. Each invalid-input parameter still signs the original outer frame, uses its precise malformed/zero-signature/wrong-inner-device payload, requires the original broad `(PermissionError, ValueError)` denial, proves zero signal/receipt/sequence **before** retry, and verifies the real retry's received signal ID.

Original SQL query selections and order are preserved, with scalar results moved into named data variables for assertions outside the worker callback. Every read callback returns only an exact tuple of integer/string scalars; no Row/RowMapping/cursor escapes. Setup returns `None`. The real sequence store's original runs under the same tracked test exercise and commits before production ingress publishes a stop; the actual bounded stop queue is neither seeded nor patched. `_receive_stop_signal` retains its actual `receive()` and one-second bound/type assertion.

These tests do not run a server/socket listener or robot: the original scripted socket feeds real session parsing and verification. Their seeded device material and supplied pairing keys are explicit test context. No claim of installed pairing, attended input, physical stop delivery, broader consumer migration, whole-suite or full-goal completion follows.
