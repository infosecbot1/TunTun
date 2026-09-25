# External signed-ingress migration design and device-case implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT alone applies Python and executes all runtimes; agents supply independent source proposals/reviews.

**Goal:** Migrate the remaining15 external consumers/27 cases onto accepted guest custody, preserving real signing, session ingress, persistent sequence, stop queue, challenge timing and every original rejection/success oracle.

**Architecture:** Reuse verified lockout_case[guest_identity_base] unchanged. Keep real CoreReachySession scripted receive loop/ProductionReachySignedEventIngress/PersistentSequenceStore and existing helpers. Each test has one canonical tracked exercise and canonical committed setup/read rollback; actual services retain their own commits. No production behavior or new resource ownership changes.

**Tech Stack:** Existing pytest-asyncio, SQLCipher, Ed25519/HMAC verifiers, real StopSignal queue, existing fixture clock.

## Constraints and design decisions

ROOT-only Python/import/runtime; native groups alone, 180-second process-group supervisor,512MiB floor, existing venv, no bytecode/cache, unique scratch /private/tmp/tuntun-external-ingress.bO6WU3. NoGitwrite/install/network/listener/installedDB/credentials/nativeauth/VPN/robot/newfactory/newengine/reopen/no-op-close/manualcleanup/quarantineclear. Existing linked worktree preserved; user standing approval covers small internal design changes.

Chosen approach: accepted guest fixture + test-local canonical SQL adapters. Retaining legacy per-test factories violates current custody; deleting/weakening assertions loses original scope. No larger production abstraction is needed. The two advancing-clock cases use only a test-local keyword-to-positional adapter delegating to the exact same accepted clock; resolver-delay uses its original separate instrumented clock. Stop helpers preserve their original fixed time snapshot rather than inventing a clock-object identity requirement.

Missing-device source evidence: sessions.device_id is NOT NULL FK(devices.id), actual connections enable FK; original missing parameter tries to insert a referencing session. The actual sequence store first UPDATEs the exact nonrevoked device and raises replayed device sequence if no row; it never reads sessions. Use no session for the absent device, while revoked keeps original session. Adding an unrelated device or null/FK bypass would introduce a different scenario. A signed envelope can refer to the absent session UUID and must be rejected by actual absent-device UPDATE before receipt insertion. Preserve old error and zero receipts; additionally assert FK remains on and device/session counts are (0,0) missing or(1,1)revoked. This is setup correction, not a product allow-policy change.

## Task1: missing/revoked two-case test-first correction

Modify only tests/integration/identity/test_guest_cloud_signed_event_ingress.py. Imports add types.SimpleNamespace and tests.owner_lockout_support._canonical_await/_canonical_sql; register pytest_plugins=("tests.owner_lockout_support",). Preserve original helper import while other consumers remain.

- [x] Apply RED replacement below with original unconditional session seed. ROOT run exact function (two original params) under saved bounded supervisor. Expected revoked passes and missing fails FK before intended assertion. Record actual result, do not run legacy ownership.
- [x] Independently review and apply GREEN replacement below: session seed only when revoked, explicit FK/count preconditions, same real error/zero receipt assertions.
- [x] Rerun same exact function, expected2pass.
- [x] Keep no commits; remaining14 definitions untouched until their complete source proposals are read/accepted.

Exact node:
tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_rejects_missing_or_revoked_db_device

ROOT command is boundedBase + .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<unique scratchchild> '<exactnode>'.

### RED complete replacement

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

### GREEN complete replacement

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

## Remaining tasks and verification boundary

Parallel complete proposals cover ingress7defs/16cases, stop5defs/7cases, clock2defs/2cases. ROOT reads and accepts exact complete code in their artifacts before applying; no plan author or reviewer executes Python. Each subsequent code task has its own complete proposal and review checkpoint, not an unspecified implementation step. After all15 are applied, run exact27 original expanded cases (not a mixed legacy module), focused statics and final27+prior37=64 distinct controls. Counts overlap earlier runs. Verify full-source preservation outside15definitions/scaffolding and any separately proven dead shared-helper cleanup. Keep original helper until repository-wide references prove no callers. No final/home/fullsuite claim from this slice.

Self-review: original success/rejection coverage remains27, no newmatrix or reducedexpectedassertion. No production source edits, no newengine/factory lifetime. Test-only clock API adaptation and impossible-FK-session correction are explicitly scoped and separately verified. Full objective remains broader than this slice.
