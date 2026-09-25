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
            recovery_public_jwk=(case.recovery_public_jwk if public_jwk is None else public_jwk),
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
    names = ("run_id", "members_json", "member_count", "integrity_key_id", "integrity_hmac")

    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(produced.run.run_id)
            challenge = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "owner_recovery",
                produced.challenge.challenge_sha256,
                now=case.clock.now(),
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
            verifier.require_reserved(challenge, run, case.authenticator, now=case.clock.now())
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        return run, challenge, snapshot

    return await _canonical_await(case.factory, read())


async def test_real_reservation_persists_exact_bundle_and_real_options(lockout_case, monkeypatch):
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
        "webauthn_challenges",
        "owner_lockout_runs",
        "owner_lockout_retirement_snapshots",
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
        patch.setattr(WebAuthnCeremonyVerifier, "registration_options", must_not_generate_options)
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
