# External guest ceremony clock two — complete bounded proposal

> ROOT alone applies Python and runs imports/tests/statics/native operations. Source/Markdown proposal only; no Git, runtime, lifecycle or cleanup operation is authorized by this document.

**Goal:** migrate exactly the two original clock-sensitive ceremony cases to `lockout_case[guest_identity_base]`, preserving the actual 121-second expiry and 31/29/0-second trusted-clock resampling behavior.

**Architecture:** original guest seed and real signed ingress helpers run under one canonical tracked exercise; real already-composed guest services retain `case.clock`. A test-local `SimpleNamespace` only translates the existing responder's keyword `advance(seconds=...)` call to that same clock's positional `advance(delay)` API. It stores no time and creates no clock. The existing responder and all shared helpers remain unchanged.

**Scope:** only these two definitions plus deduplicated shared import/plugin scaffolding in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`. No production/fixture edit or new matrix. Other migration proposals may already supply the scaffolding; apply it once only.

## Shared scaffolding (if absent)

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_guest_cloud_signed_event_ingress.py
@@
 from datetime import datetime, timedelta
+from types import SimpleNamespace
 from typing import Any, cast
@@
     _PresentationSource,
 )
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
+
+pytest_plugins = ("tests.owner_lockout_support",)
 
 TLS_PEER_SHA256 = "2" * 64
*** End Patch
```

Retain the shared `_build_sql_identity_container` import while other callers remain. No module-wide indirect parameterization.

## Replacement 1: delayed response expiry

Replace the complete existing decorated `test_guest_cloud_ceremony_rechecks_clock_after_delayed_response` definition with:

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

## Replacement 2: resample before each next challenge

Replace the complete existing decorated `test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge` definition with:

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

## Why the adapter preserves the intended time oracle

`_AdvancingChallengeResponder.respond_to_challenge` still appends the real challenge, advances by its indexed original delay, and returns `haan`. Its adapter advances `case.clock` itself, not a copy. Production `GuestCloudConsentBootstrapService._trusted_now` reads the already-composed runtime clock delegated to that same `case.clock.now()` before issue and after response. Thus the expiry case reaches acceptance at initial time +121 seconds; the success case issues at offsets 0/31/60 and accepts at 31/60/60. The explicit original `now` argument is unchanged; it does not override the production service's resampling.

The ingress helpers retain their original fixed `_Clock(now)` per scripted session, all three genuinely signed synthetic events are persisted before the ceremony, and only then does the responder advance the shared ceremony clock. No cryptographic verifier, clock method, service, receipt result or exception is patched. Guest challenges and receipts remain real. Synthetic pairing/key resolver/TLS digest/scripted transport do not establish installed-device provenance.

The seed callback returns `None`; the one SQL read callback materializes row dictionaries inside `run_sync` and returns exact built-in list/dict/tuple values plus an integer. All original assertions and SQL are retained, no `Row` escapes, and the successful test makes no added SQL read. Both exercises return `None`. Existing service/ingress commits remain independent; fixture teardown is sole owner.

## ROOT-only bounded verification

- [ ] Independently review both complete replacements, exact same-clock adapter and current guest fixture.
- [ ] Apply only the two definitions and necessary shared scaffolding, coordinating disjoint module edits. Preserve `_AdvancingChallengeResponder` and every existing helper.
- [ ] Verify only these two original selected nodes through the existing accepted native-alone supervisor; do not run the old helper or entire module as a RED. A missing fixture/import failure proves only harness wiring.
- [ ] Record actual terminal result, accepted cleanup, final source pins, static checks and preservation outside this bounded slice. Existing 121 and 31/29/0 assertions must pass unchanged; no weaker timing oracle or additional case.

No runtime acceptance claim is made. The separately documented missing-device FK decision is not part of this two-case patch.
