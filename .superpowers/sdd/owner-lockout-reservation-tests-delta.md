# Actual reservation producer: fixture and test delta

2026-09-24, source-only implementation aid for ROOT. No Python file was changed, imported, executed or tested. No Git, network, installed database, native authentication or cleanup operation was performed. The artifact specifies only accepted-custody fixture changes and finite reservation tests; it does not implement candidate verification or claim project completion.

The agreed producer is `OwnerLockoutReservationService(factory, clock, authority, authenticator, relying_party, *, binding_root, binding_key_id)`. It constructs the real `WebAuthnCeremonyVerifier` internally. `reserve(expected_scope=..., idempotency_key=..., recovery_public_jwk=...)` returns `OwnerLockoutReservedOptions(run, challenge)`; only exact live `reserved` replay returns options. Progressed or terminal exact runs return their actual authenticated run and `challenge=None`; live expiry denies. This delta uses the natural new module name `services/auth/owner_lockout_reservation.py`; if ROOT chooses another module, only the import changes.

## Minimal accepted fixture change

Use a separate `reservation_inputs` phase adjacent to the existing `snapshot_probe` early yield in `tests/owner_lockout_support.py:2139`. This occurs after authentic synthetic ownership reconciliation and ordinary prior-authority production, but **before** generation of replacement keys/run UUIDs, manual canonical challenge insertion, run/snapshot insertion, candidate construction, or factor production. Do not consume the default fixture and delete/reset seeded records.

1. Add `"reservation_inputs"` to the existing phase-normalization set at approximately line 1930, mapping it to `pending_action` exactly like `snapshot_probe`.
2. Keep the existing `snapshot_probe` branch and its yielded shape unchanged. Add this new adjacent branch immediately after it and before `private, public_private = ...`. Imports in the code block are shown locally so the proposed delta is self-contained; ROOT may move them to the file import section.

```python
        if record_probe == "reservation_inputs":
            from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty

            relying_party = WebAuthnRelyingParty(
                rp_id="localhost",
                origin="http://localhost:8787",
                rp_name="Tuntun",
            )
            recovery_key = ec.derive_private_key(73, ec.SECP256R1())
            require_owner_observation(custody)
            yield SimpleNamespace(
                factory=factory,
                clock=clock,
                authenticator=authenticator,
                scope=scope,
                scope_authority=scope_authority,
                relying_party=relying_party,
                recovery_public_jwk=_public_jwk(recovery_key),
                services=services,
                old_id=old.id,
                binding_root=keys.action_parameters.root_key,
                binding_key_id=keys.action_parameters.key_id,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            return
```

`scope_authority`, `keys`, `services`, `scope`, `factory`, `clock` and `authenticator` already exist at this exact insertion point. No new factory, engine, raw connection, ownership directory, teardown function or resource registry is needed. The branch returns through the existing fixture `finally: await _close_fixture(custody, primary)`.

Expose only the public recovery JWK, not the synthetic private key: reservation needs no signature. Key generation is the existing synthetic `ec.derive_private_key` pattern, with no native keychain/authenticator call. Service options should use genuine generated challenge bytes; deterministic monkeypatches of its module's `uuid4` or `secrets.token_bytes` are optional for a targeted collision case, not needed for the initial positive tests.

## Initial executable test module

Proposed file: `tests/integration/storage/test_owner_lockout_reservation.py`. These bodies use the exact agreed constructor/output from dependencies exposed by the fixture. Missing producer code initially fails at `_service(case)` inside the test body, after genuine fixture setup and with accepted teardown; the fixture does not import the absent service. This is an absent-surface RED, not a claimed behavioral RED. Once ROOT's smallest importable implementation exists, the actual persistence/options assertions must supply the behavioral RED before fixing the producer. Do not replace the real producer with a fixture constructor to make the tests collect or pass. ROOT can copy the fixture delta, helpers and first two tests immediately; the third initial test is a finite changed-key follow-on.

```python
from __future__ import annotations

import base64
import hashlib
import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_records import (
    RetirementSnapshot,
    parse_snapshot_columns,
)
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.owner_lockout_support import _canonical_await, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _unb64url(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _service(case):
    from tuntun_core.services.auth.owner_lockout_reservation import (
        OwnerLockoutReservationService,
    )

    return OwnerLockoutReservationService(
        case.factory,
        case.clock,
        case.scope_authority,
        case.authenticator,
        case.relying_party,
        binding_root=case.binding_root,
        binding_key_id=case.binding_key_id,
    )


async def _reserve(case, request_id, *, public_jwk=None, expected_scope=None):
    return await _canonical_await(
        case.factory,
        _service(case).reserve(
            expected_scope=case.scope if expected_scope is None else expected_scope,
            idempotency_key=request_id,
            recovery_public_jwk=(
                case.recovery_public_jwk if public_jwk is None else public_jwk
            ),
        ),
    )


async def _prior_before_reservation(case):
    async def read():
        async with owner_original(case.factory) as original:
            snapshot = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                case.scope,
                run_id=UUID(int=190000),
                recovery_generation=1,
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        return snapshot

    return await _canonical_await(case.factory, read())


async def _read_reserved_bundle(case, produced):
    assert produced.challenge is not None
    names = (
        "run_id", "members_json", "member_count", "integrity_key_id", "integrity_hmac"
    )

    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(produced.run.run_id)
            challenge = (
                await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                    "owner_recovery",
                    produced.challenge.challenge_sha256,
                    now=case.clock.now(),
                )
            )
            packed = await original.run_sync(
                lambda tx: tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT run_id,members_json,member_count,integrity_key_id,integrity_hmac "
                        "FROM owner_lockout_retirement_snapshots WHERE run_id=?",
                        (str(produced.run.run_id),),
                    ).fetchall()
                )
            )
            assert len(packed) == 1
            snapshot = parse_snapshot_columns(
                dict(zip(names, packed[0], strict=True)), run, case.authenticator
            )
            verifier = OwnerLockoutChallengeVerifier(
                binding_root=case.binding_root,
                binding_key_id=case.binding_key_id,
            )
            verifier.require_reserved(
                challenge, run, case.authenticator, now=case.clock.now()
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        return run, challenge, snapshot

    return await _canonical_await(case.factory, read())


async def test_real_reservation_persists_exact_bundle_and_real_options(
    lockout_case, monkeypatch
):
    case = lockout_case
    before = dict(await case.snapshot())
    assert before["owner_lockout_runs"] == ()
    assert before["owner_lockout_retirement_snapshots"] == ()
    prior = await _prior_before_reservation(case)
    assert prior.members
    actual_options = []
    real_options = WebAuthnCeremonyVerifier.registration_options

    def registration_options(verifier, **kwargs):
        result = real_options(verifier, **kwargs)
        actual_options.append(result)
        return result

    custody = owner_custody_for(case.factory)
    allocation_start = len(custody["originals"])
    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", registration_options)
        result = await _reserve(case, uuid4())
    produced_originals = custody["originals"][allocation_start:]
    assert len(produced_originals) == 1
    original = produced_originals[0][0]
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert len(actual_options) == 1

    run, challenge, snapshot = await _read_reserved_bundle(case, result)
    assert run == result.run and challenge == result.challenge
    assert run.state == "reserved" and run.revision == 1
    assert run.candidate is run.binding is run.factors is run.replacement is None
    assert run.scope == case.scope
    assert run.recovery_generation_before == 1
    assert run.reservation.recovery_generation_after == 2
    assert challenge.consumed_at is None
    assert challenge.expires_at - challenge.issued_at == timedelta(seconds=120)
    assert challenge.public_key_options_json == (
        actual_options[0].public_key_options_json.encode("utf-8")
    )
    assert challenge.challenge_bytes == actual_options[0].challenge
    assert len(challenge.challenge_bytes) == 32
    assert hashlib.sha256(challenge.challenge_bytes).digest() == challenge.challenge_sha256

    options = json.loads(challenge.public_key_options_json)
    assert _unb64url(options["challenge"]) == challenge.challenge_bytes
    assert options["rp"]["id"] == case.relying_party.rp_id
    assert options["rp"]["name"] == case.relying_party.rp_name
    assert _unb64url(options["user"]["id"]) == base64.b64decode(run.reservation.user_handle_b64)
    assert options["authenticatorSelection"]["userVerification"] == "required"
    assert options["pubKeyCredParams"] == [{"type": "public-key", "alg": -7}]
    assert options["attestation"] == "none" and options["timeout"] == 120_000
    expected_snapshot = RetirementSnapshot.model_validate(
        {**prior.model_dump(mode="python"), "run_id": str(run.run_id)}, strict=True
    )
    assert snapshot == expected_snapshot
    assert ("webauthn_challenges", str(challenge.id)) not in {
        (member.kind, member.locator) for member in snapshot.members
    }

    after = dict(await case.snapshot())
    assert after.keys() == before.keys()
    bundle_tables = {
        "webauthn_challenges", "owner_lockout_runs", "owner_lockout_retirement_snapshots"
    }
    for table in before:
        if table in bundle_tables:
            assert len(after[table]) == len(before[table]) + 1
            assert set(before[table]).issubset(set(after[table]))
        else:
            assert after[table] == before[table]


async def test_reserved_request_replay_returns_original_options_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    request_id = uuid4()
    first = await _reserve(case, request_id)
    before = await case.snapshot()
    case.clock.advance(1)

    def must_not_generate_options(*args, **kwargs):
        raise AssertionError("reserved replay must not generate another challenge/options")

    with monkeypatch.context() as patch:
        patch.setattr(
            WebAuthnCeremonyVerifier, "registration_options", must_not_generate_options
        )
        replay = await _reserve(case, request_id)
    assert replay.run == first.run and replay.challenge == first.challenge
    assert await case.snapshot() == before


async def test_same_reservation_request_cannot_change_recovery_key(lockout_case):
    case = lockout_case
    request_id = uuid4()
    await _reserve(case, request_id)
    before = await case.snapshot()
    different_key = _public_jwk(ec.derive_private_key(83, ec.SECP256R1()))
    with pytest.raises(PermissionError):
        await _reserve(case, request_id, public_jwk=different_key)
    assert await case.snapshot() == before
```

The only Pydantic expected-record transformation above is an in-memory comparison of a genuine pre-run snapshot after substituting the server-generated run ID. It writes or seals no record and supplies no authority to the service. The stored snapshot is independently authenticated with the actual run and authenticator. This catches the important erroneous order “insert challenge, then freeze snapshot”. A successful service call plus `load_in_uow` alone would not prove that ordering.

The one-original positive assertion matches the adopted one-writer reservation design. Capture allocation count after the explicit pre-run observer closes and before the actual service call, then inspect it before opening any readback. If ROOT deliberately chooses two producer UoWs, change that oracle only with a documented lifecycle reason; do not remove exact-original custody checks.

## Finite follow-on negatives

After the initial three tests establish genuine production, add only the following focused cases. Denial code strings should match ROOT's actual implementation, rather than inventing a competing taxonomy here; assertions must still distinguish the intended boundary when a more general failure could mask it.

1. **Another unfinished request.** Make one real reservation; send a different request UUID with the same scope/key. Require denial and full-table identity. It must not return the old run as if idempotency keys were equivalent. This sequential case verifies the unfinished-owner constraint without attempting a blocking same-filesystem-lease race on one event loop.
2. **Canonical key/request validation before allocation.** Parameterize zero UUID, a UUID string, `b"{}"`, and an otherwise valid JWK prefixed with whitespace. Snapshot first, record accepted custody original count, call `reserve`, assert its declared TypeError/ValueError/PermissionError and no new original allocation; then compare all tables. Canonical valid key bytes must pass the positive test. A private `d` member can be a fifth small shape case using a synthetic scalar only; no external/private user key is used.
3. **Reauthenticated scope.** Use `OwnerLockoutScope.model_validate` over the fixture scope with a different installation-epoch UUID or owner generation, then call actual `reserve`. Expect signed-scope/current-owner denial and unchanged database. Do not patch the lease's validator or replace its result. The expected scope is a checked hint, not browser authority.
4. **Elapsed live replay.** Make a real reservation, advance to its exact stored expiry, and repeat its request. Require live-expiry denial and unchanged database; options generation must not be called. Advancing a clock does not authorize changing its stored phase to `expired` in a fixture.
5. **Insertion rollback, three boundaries.** Parameterize failure immediately after real canonical challenge insert, real `owner_lockout_runs` insert, and real `owner_lockout_retirement_snapshots` insert. Wrap and delegate the actual insertion, set a reached marker only after it returned, then raise one retained sentinel exception. For the challenge use `SqlWebAuthnChallengeRepository.insert_in_uow`; for the two records wrap the existing `_insert_evidence_in_tx` helper and filter on the exact table name. Require the identical sentinel, exactly one reached boundary, terminal rollback/release of the bound original, and full-table identity. No stubbed insertion result and no manual row deletion.
6. **Time crossing after actual bundle insert.** Wrap the actual `insert_reserved_in_uow`, call it, then advance to the run's original expiry before returning. Require the outer service's fresh precommit deadline check to roll the three-row bundle back. Prove the real method returned a revision-1 run before the injected clock change.
7. **Cancellation after real insertion.** At that same post-insertion seam, record the actual bound original, cancel the current tracked task and await an event. Require the original cancellation, positive rollback/release, and full-table identity. Use `_canonical_await`/existing custody, with no new worker cleanup mechanism.

8. **Expired entry cannot become live through clock regression in lookup.** Create a real reservation at `T`; advance the fixture clock to its exact `T+120s` deadline before replay begins. Wrap and await the real `find_reservation_request_in_uow`; only after that genuine lookup returns the stored run, make the subsequent clock observation report `T+119s` through an offset on the real clock. The replay must deny from the retained started time/regression check, without returning options or changing any table. Mark that the genuine lookup returned before applying the offset. Keep the options-generation tripwire from the ordinary replay test. This case must not merely pass because a nonexistent request or malformed row denied early.
9. **Final replay time cannot precede the replay reader's observation.** Start real replay at `T+1s`; after the actual request lookup, advance the real clock so the reader's `observed_at` is `T+2s`. After the actual reserved-bundle/challenge reader has returned, make the final clock observation `T+1.5s`. Thus final time is still after `started` and the original `created_at`, but before `observed_at`. Assert the returned stored bundle was genuinely reached, denial occurs, and every row remains unchanged. An offset on `clock.now` preserves the production reader and avoids a fabricated result. Hook ROOT's actual awaited replay-reader method, not a helper guessed from this proposal.
10. **Final insert time cannot precede the insertion observation.** Start a new real reservation at `T`; advance the clock during an earlier real awaited scope/snapshot step so insertion is observed at `T+1s`. Wrap and await actual `insert_reserved_in_uow`, assert it returned the real revision-1 bundle, then make final time `T+0.5s`. Final time is still after the reservation's original creation/start time, but before retained `inserted_at`. Require regression denial, positive original rollback/release, and full-table identity. This differentiates the new observation fence from only checking `created_at` or expiry.

ROOT's service now retains `started`, `observed_at` and `inserted_at`; these three cases test those existing guards and introduce no new clock policy. Ensure injected times actually satisfy each stated ordering with assertions inside the wrapper. Initial RED2 remains the first execution target; the temporal cases are finite follow-ons, not a prerequisite for creating that baseline. Do not describe any count as passing until actual execution reports it.

Missing/overflow epoch and retirement-capacity denial already have accepted repository boundaries (`test_owner_lockout_record_boundaries.py`). One service wiring control can reuse one of those existing synthetic preparation helpers inside a rolled-back original to prove the service cannot initialize/reset an invalid epoch. Do not turn this reservation increment into a new large corrupt-storage matrix, new installation fixture, or seeded terminal phase.

Progressed/terminal replay semantics are specified but should not be manufactured by resealing a candidate or mutating a reserved row into a fake completed phase in these producer acceptance tests. Add their genuine transitions when the actual candidate/closure producers are available. Existing lower-layer seeded fixtures remain useful for their existing readers; they do not prove the new production path.

A lost commit reply test must follow ROOT's final reservation readback contract: inject only after the actual reservation writer's `UnitOfWork.commit`, retain the identical primary and the exact original, and count every accepted-custody original before any independent observer. Never make a broad test accept either success or failure. If the service performs readback, assert it starts only after positive terminal release and returns the same authenticated three-row bundle without generating new UUIDs/options; if the agreed implementation deliberately returns the original error, assert no automatic allocation/retry and authenticate the durable bundle afterward. This does not change the service policy or infer authorization for public replay.

## Boundaries preserved

All tests run against the existing synthetic `issued_install` and its owned temporary SQLCipher database, actual signed enrollment closure and ordinary prior-authority rows. They do not call native authentication: real `registration_options` only formats options. No `VerifiedWebAuthnRegistration`, attestation result, candidate evidence, PIN/recovery factor, session or qualification is invented. No old credential or recovery verifier should change; the positive all-table diff directly checks that.

Use existing `owner_original`, `_canonical_await`, `owner_custody_for`, and fixture teardown only. Preserve exact original references until terminal, and keep observers outside unresolved writers. A correct same-lease producer serializes competing reservation calls; do not block the event loop by opening a second synchronous filesystem lease while the first is awaiting SQL.
