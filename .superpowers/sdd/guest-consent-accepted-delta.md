# Accepted Guest Consent Migration Implementation Plan

> **For agentic workers:** ROOT alone applies Python and runs Python/import/pytest/static/native operations. Use the existing reviewed subagent-driven implementation workflow. This artifact is source-only; no Git/commit step is authorized.

**Goal:** Migrate exactly the two existing guest-consent cases to `lockout_case[identity_base]` without weakening their receipt, revocation, decline or audit predicates.

**Architecture:** Reuse the fixture's existing full identity composition, household, factory, keys, clock and custody. Add only the original synthetic device/session/presentation data on that household. Actual guest services produce and read the signed challenges/receipts under canonical tracked workers; the fixture remains the sole cleanup owner.

**Tech Stack:** Existing pytest, `GuestSessionConsentService`, SQL repositories, receipt signer, audit ledger, canonical worker/original helpers and accepted issued-install owner fixture.

## Global constraints and source boundary

- ROOT alone edits Python and executes any Python/import/test/format/type-check/native operation. This author used source-only shell and Markdown `apply_patch`.
- No new cases, fixture branch, production behavior, engine, factory, owner, resource reopen, close replacement, manual close or cleanup. No installed database/credentials/native authentication, listener, VPN, robot, network, install, Git write or quarantine operation.
- Modify only imports/plugin declaration, one new narrow test-data helper, and the two named tests in `tests/integration/identity/test_profile_consent_migration.py`.
- Baseline file SHA-256: `689392458d6989df25d503769b5c9c1188f615b99c357a32a7a2e752cfa64f98`.
- Keep `_build_sql_identity_container`, `_build_sql_uow_factory`, `_insert_guest_consent_context`, every other shared helper, every legacy test and their lifecycle/cleanup code unchanged. Before this two-case migration, this module had **12 in-module** `_build_sql_identity_container` call sites, including the two targets; **10 other in-module consumers** remain unchanged after this migration. A broader inventory also identified **15 external consumers** in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`, all unchanged. Thus 25 helper consumers remain after only this two-case migration. The shared direct full-builder expression remains an outstanding legacy call; do not delete/move/rename its helper after addressing only the ten in-module consumers or claim this migration makes the module runnable as a whole.
- Only each target receives the indirect fixture marker. `pytest_plugins` exposes the fixture but is not module-wide parametrization. Never select the whole module for native execution.

## Original predicates preserved

The roundtrip still uses CLOUD_REASONING, `phase1-disclosure-v1`, response `haan`, real challenge issuance, actual accepted receipt and actual current-receipt HMAC verification. It retains `current.id == granted.id`, false revoked grant, exact revocation at `now + 1 second`, subsequent `current_guest_session_consent_required`, accepted/consumed challenge time, the exact two ordered receipt rows and both `guest.consent.granted` / `guest.consent.revoked` audit actions.

The decline still uses CLOUD_TTS, `phase1-disclosure-v1`, real challenge issuance and response `no`. It retains `guest_disclosure_declined`, committed challenge state `("denied", utc_storage(now))`, and zero receipts for that exact challenge. The public denial follows the real service's commit; it is not an injected exception.

The new data helper preserves the original device values exactly: kind `reachy`, fingerprint `fixture-{device_id}`, `b"public-key"`, signing key ID `guest-disclosure-test-key`, last sequence `1`, paired time `now`, and no revocation. It reuses the unchanged presentation-event helper with sequence `1` and active-session helper with no speaker. The remote presentation row and device material remain explicitly **synthetic fixture inputs**, as in the original tests; this does not prove ingress envelope verification, real device provenance or attended disclosure. Real challenge/consent signatures, service decisions, persistence and audit behavior are exercised after those fixture inputs.

## Task 1: Apply only the two-case migration

**File:** `tests/integration/identity/test_profile_consent_migration.py`.

**Interfaces:** Existing `lockout_case[identity_base]` exposes `phase`, `identity`, `services`, `household_id`, `factory`, `keys`, `clock` and `custody`. `_canonical_await(factory, coroutine)` tracks/settles the worker; `_canonical_sql(factory, operation, commit=False)` uses the existing `owner_original` with actual outcome/release checks. Guest services already share the fixture factory and real receipt/audit keys.

- [ ] ROOT preserves the pre-edit source for later byte comparisons.
- [ ] ROOT applies the import/plugin delta below.

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_profile_consent_migration.py
@@
 from datetime import UTC, datetime, timedelta
+from types import SimpleNamespace
 from typing import cast
@@
 from tests.identity_support import (
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
+
+pytest_plugins = ("tests.owner_lockout_support",)
 
 _REACHY_SIGNING_KEY_ID = "ed25519:reachy-edge:v1"
*** End Patch
```

- [ ] ROOT replaces the complete contiguous section beginning with the `@pytest.mark.asyncio` decorator immediately before `test_sql_guest_consent_roundtrip_revokes_current_receipt_and_records_guest_audits` and ending immediately before the `@pytest.mark.asyncio` decorator for `test_sql_guest_challenge_with_restored_within_session_expiry_accepts_hmac`, with the complete block below. The next existing decorator/test must remain unchanged.

```python
async def _seed_accepted_guest_consent_context(
    case: SimpleNamespace,
    *,
    device_id: UUID,
    session_id: UUID,
    presentation_receipt_id: UUID,
    purpose: GuestConsentPurpose,
    disclosure_version: str,
    now: datetime,
) -> None:
    assert case.phase == "identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services

    def insert_context(connection):
        # Original synthetic device/presentation input, not verified Reachy ingress.
        # The accepted fixture already owns this household; do not insert it again.
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,"
            "last_sequence,paired_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,NULL)",
            (
                str(device_id),
                str(case.household_id),
                "reachy",
                f"fixture-{device_id}",
                b"public-key",
                "guest-disclosure-test-key",
                1,
                utc_storage(now),
            ),
        )
        _insert_guest_disclosure_presentation_event(
            connection,
            household_id=case.household_id,
            device_id=device_id,
            session_id=session_id,
            presentation_receipt_id=presentation_receipt_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            occurred_at=now,
            device_sequence=1,
        )
        _insert_active_session(
            connection,
            household_id=case.household_id,
            device_id=device_id,
            session_id=session_id,
            now=now,
        )

    await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, insert_context, commit=True),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_sql_guest_consent_roundtrip_revokes_current_receipt_and_records_guest_audits(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    household_id = case.household_id
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_reasoning"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    await _seed_accepted_guest_consent_context(
        case,
        device_id=device_id,
        session_id=session_id,
        presentation_receipt_id=presentation_receipt_id,
        purpose=purpose,
        disclosure_version=disclosure_version,
        now=now,
    )

    guest_consents = case.services.guest_consents
    challenge = await _canonical_await(
        case.factory,
        guest_consents.issue_challenge(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_REASONING,
            disclosure_version,
            presentation_receipt_id,
            now,
        ),
    )
    granted = await _canonical_await(
        case.factory,
        guest_consents.accept_challenge(challenge.id, "haan", now),
    )
    current = await _canonical_await(
        case.factory,
        guest_consents.require_current(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_REASONING,
            now,
        ),
    )
    revoke_time = now + timedelta(seconds=1)
    revoked = await _canonical_await(
        case.factory,
        guest_consents.revoke(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_REASONING,
            revoke_time,
        ),
    )

    assert current.id == granted.id
    assert revoked.granted is False
    assert revoked.revoked_at == revoke_time
    with pytest.raises(ConsentDenied, match="current_guest_session_consent_required"):
        await _canonical_await(
            case.factory,
            guest_consents.require_current(
                household_id,
                session_id,
                ConsentPurpose.CLOUD_REASONING,
                revoke_time,
            ),
        )

    def read_state(connection):
        challenge_state = connection.exec_driver_sql(
            "SELECT state,consumed_at FROM guest_disclosure_challenges WHERE id=?",
            (str(challenge.id),),
        ).one()
        receipt_rows = connection.exec_driver_sql(
            "SELECT granted,revoked_at FROM guest_session_consent_receipts "
            "WHERE session_id=? ORDER BY issued_at,id",
            (str(session_id),),
        ).all()
        audit_actions = [
            json.loads(str(body))["action_code"]
            for (body,) in connection.exec_driver_sql(
                "SELECT canonical_body_json FROM audit_receipts ORDER BY ordinal",
            ).all()
        ]
        return (
            tuple(challenge_state),
            tuple(tuple(row) for row in receipt_rows),
            tuple(audit_actions),
        )

    challenge_state, receipt_rows, audit_actions = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_state),
    )
    assert tuple(challenge_state) == ("accepted", utc_storage(now))
    assert [tuple(row) for row in receipt_rows] == [
        (1, None),
        (0, utc_storage(revoke_time)),
    ]
    assert "guest.consent.granted" in audit_actions
    assert "guest.consent.revoked" in audit_actions


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_sql_guest_challenge_decline_consumes_challenge_without_minting_receipt(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    household_id = case.household_id
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_tts"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    await _seed_accepted_guest_consent_context(
        case,
        device_id=device_id,
        session_id=session_id,
        presentation_receipt_id=presentation_receipt_id,
        purpose=purpose,
        disclosure_version=disclosure_version,
        now=now,
    )

    guest_consents = case.services.guest_consents
    challenge = await _canonical_await(
        case.factory,
        guest_consents.issue_challenge(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_TTS,
            disclosure_version,
            presentation_receipt_id,
            now,
        ),
    )
    with pytest.raises(ConsentDenied, match="guest_disclosure_declined"):
        await _canonical_await(
            case.factory,
            guest_consents.accept_challenge(challenge.id, "no", now),
        )

    def read_state(connection):
        challenge_state = connection.exec_driver_sql(
            "SELECT state,consumed_at FROM guest_disclosure_challenges WHERE id=?",
            (str(challenge.id),),
        ).one()
        receipt_count = connection.exec_driver_sql(
            "SELECT count(*) FROM guest_session_consent_receipts WHERE challenge_id=?",
            (str(challenge.id),),
        ).scalar_one()
        return tuple(challenge_state), receipt_count

    challenge_state, receipt_count = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_state),
    )
    assert tuple(challenge_state) == ("denied", utc_storage(now))
    assert receipt_count == 0


```

## Task 2: ROOT-only bounded verification

- [ ] ROOT has the independent reviewer check the complete delta and resulting source. Preserve the original assertions and exact device/session/presentation values; confirm no shared-helper or other-test changes, no late registration and no added closer.
- [ ] If using a missing-helper RED split, apply imports/plugin and only the two complete replacement test definitions first. Select exactly the two nodes below; the expected new-boundary failure is missing `_seed_accepted_guest_consent_context` after genuine `identity_base` fixture entry. Then apply the complete helper above. This is a proposed sequence, not an already-observed RED result.
- [ ] ROOT runs only these two nodes inside the existing bounded native-alone supervisor, with the existing 180-second / 512-MiB limits. Do not execute the full legacy module or any sibling node. Expected cardinality is two unparametrized behavioral cases, each with the single indirect `identity_base` value.

```text
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_consent_roundtrip_revokes_current_receipt_and_records_guest_audits
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_challenge_decline_consumes_challenge_without_minting_receipt
```

- [ ] ROOT performs focused static/format checks and records actual results and final source hash separately. Byte-compare unchanged shared helpers and the module prefix/tail outside the deliberate imports/new-helper/target-test slice.
- [ ] Confirm the shared helper still has ten untouched in-module legacy consumers plus 15 external consumers in `test_guest_cloud_signed_event_ingress.py`; do not interpret the remaining constructor's unchanged missing dependency or its unselected native lifetimes as covered by these two cases. These are helper-call counts, not the repository's direct named full-builder-expression count.

## Self-review and evidence limits

The guest service takes explicit operation times; the migration intentionally retains the original `revoke_time = now + timedelta(seconds=1)` without advancing the fixture clock. Real challenge/consent signature generation uses the existing receipt signer; `require_current` checks the stored grant signature. Real audit append calls run under the existing identity audit ledger. No signer, repository, audit writer, guest service or denial is replaced.

The only fixture-data deviation is necessary household reuse: the old helper's household insert is omitted because the accepted owner already owns that household. All original device/session/presentation fields remain. There is no new owner/subject/session cleanup authority or family writer/qualification call. Canonical SQL uses actual owned originals for setup commit and read rollback; service-owned transactions are observed under canonical workers and fixture teardown remains unchanged.

This proposal preserves two existing cases; it makes no claim of passing tests, whole-module compatibility, remaining legacy migration completion, true Reachy presentation provenance, or production-home/full-goal completion.

## First execution failure and exact correction

ROOT's saved `guest-consent-first-terminal.json`, chunk `3fbcb4`, exited 1 with both selected cases failing during final `read_state` return through `AsyncUnitOfWork.run_sync` / `_reject_worker_result`: `unit-of-work operations must return a synchronous data value`. The guest service operations had progressed to readback, but the proposal originally returned SQLAlchemy `Row` instances from `.one()` and `.all()`. Fully fetching rows does not make their wrapper types acceptable to this closed worker-result boundary. This was a test-harness defect in this proposal, not evidence that either full migrated test passed.

The complete code above is corrected only at those two return statements. Convert the roundtrip challenge row to `tuple`, each ordered receipt row to `tuple` within an outer tuple, and audit actions to a tuple; convert the decline challenge row to `tuple`, retaining the scalar receipt count. Materialization occurs on the synchronous worker before `run_sync` inspects/returns the value. The selected scalar values are strings, integers and `None`, all accepted exact atomics. The inspector is not changed or bypassed.

All SQL, predicates, ordering, service calls, explicit times, exception matches and original assertions remain unchanged. The existing `[tuple(row) for row in receipt_rows]` oracle still compares exactly the same ordered values; audit membership and the decline tuple/count checks retain their semantics. This matches the applied local-authority revocation readback's existing tuple-materialization pattern.

The first terminal includes the existing strong-quarantine diagnostic. Neither this correction nor this proposal authorizes clearing quarantine, changing cleanup, closing rejected values, reviving the terminated process/session, or claiming successful native release from that failed run. ROOT alone applies the test-only correction and supplies any separately authorized fresh selected-node verification. No corrected-result pass is claimed here.
