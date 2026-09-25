from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.services.auth.owner_passkeys import _seal_webauthn_challenge
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_candidate import (
    _attestation,
    _candidate_proof,
    _closed_allocations,
    _verify_candidate,
)
from tests.integration.storage.test_owner_lockout_reservation import _reserve
from tests.integration.storage.test_production_owner_passkeys import _registration_attestation
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


@pytest.mark.parametrize("change", ["challenge", "prior", "epoch"])
async def test_final_writer_reauthenticates_actual_state_after_real_crypto(
    lockout_case, monkeypatch, change
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    real_load = SqlOwnerLockoutRepository.load_in_uow
    verified, changed = [], []

    def verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        assert result.user_verified
        verified.append(result)
        return result

    async def load(repository, run_id):
        run = await real_load(repository, run_id)
        if verified and not changed:
            assert run == reserved.run
            original = repository._uow
            if change == "challenge":
                challenge = await original.webauthn_challenges.find_open_by_id_in_uow(
                    "owner_recovery", reserved.challenge.id, now=case.clock.now()
                )
                options = json.loads(challenge.public_key_options_json)
                options["rp"]["name"] = "Changed authenticated name"
                replacement = _seal_webauthn_challenge(
                    case.binding_root,
                    replace(
                        challenge,
                        public_key_options_json=json.dumps(options, separators=(",", ":")).encode(),
                    ),
                )
                assert replacement.challenge_sha256 == challenge.challenge_sha256
                assert replacement.snapshot_hmac != challenge.snapshot_hmac
                count = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE webauthn_challenges SET public_key_options_json=?,"
                            "snapshot_hmac=? WHERE id=?",
                            (
                                replacement.public_key_options_json,
                                replacement.snapshot_hmac,
                                str(challenge.id),
                            ),
                        ).rowcount
                    )
                )
            elif change == "prior":
                count = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE webauthn_credentials "
                            "SET credential_version=credential_version+1 WHERE id=?",
                            (str(case.old_id),),
                        ).rowcount
                    )
                )
            else:
                count = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE owner_admin_recovery_epochs "
                            "SET owner_admin_recovery_generation=owner_admin_recovery_generation+1 "
                            "WHERE household_id=? AND owner_subject_id=?",
                            (case.scope.household_id, case.scope.owner_subject_id),
                        ).rowcount
                    )
                )
            assert count == 1
            changed.append(original)
        return run

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        patch.setattr(SqlOwnerLockoutRepository, "load_in_uow", load)
        start = len(custody["originals"])
        expected = {
            "challenge": "owner_lockout_candidate_challenge_changed",
            "prior": "owner_lockout_prior_authority_changed",
            "epoch": "owner_lockout_recovery_generation_changed",
        }[change]
        with pytest.raises(PermissionError, match="^" + expected + "$"):
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    originals = _closed_allocations(custody, start, ("rolled_back", "rolled_back"))
    assert len(verified) == 1 and changed == [originals[1]]
    assert await case.snapshot() == before


async def test_real_attestation_cannot_stage_existing_canonical_credential_id(lockout_case):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    existing_ids = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tuple(
                row[0]
                for row in tx.exec_driver_sql(
                    "SELECT credential_id_bytes FROM webauthn_credentials WHERE id=?",
                    (str(case.old_id),),
                ).fetchall()
            ),
        ),
    )
    assert len(existing_ids) == 1 and type(existing_ids[0]) is bytes
    attestation = _registration_attestation(
        private_key=ec.derive_private_key(79, ec.SECP256R1()),
        challenge=reserved.challenge.challenge_bytes,
        credential_id=existing_ids[0],
    )
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    with pytest.raises(PermissionError, match="^owner_lockout_replacement_credential_collision$"):
        await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    _closed_allocations(custody, start, ("rolled_back", "rolled_back"))
    assert await case.snapshot() == before


async def test_signed_intent_can_expire_after_actual_stage_before_original_deadline(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    real_now = case.clock.now
    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() - timedelta(seconds=119))
        proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_stage = SqlOwnerLockoutRepository.stage_candidate_in_uow
    staged = []

    async def stage(repository, observed_run, staged_run, *, now):
        result = await real_stage(repository, observed_run, staged_run, now=now)
        assert result.state == "candidate_verified"
        staged.append(repository._uow)
        case.clock.advance(2)
        assert case.clock.now() < reserved.challenge.expires_at
        return result

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", stage)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_candidate_proof_expired$"):
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    originals = _closed_allocations(custody, start, ("rolled_back", "rolled_back"))
    assert staged == [originals[1]]
    assert await case.snapshot() == before
