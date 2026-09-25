# Candidate attestation: initial executable test delta

Source-only proposal, 2026-09-24. Target module:
`tests/integration/storage/test_owner_lockout_candidate.py`. This is the bounded
three-case integration slice, not the full candidate/security matrix. No Python was
edited, imported or executed while preparing it.

## Minimal fixture addition

In the existing `record_probe == "reservation_inputs"` early-yield namespace in
`tests/owner_lockout_support.py`, expose the already constructed synthetic signing
key alongside its existing public JWK:

```python
                recovery_private_key=recovery_key,
                recovery_public_jwk=_public_jwk(recovery_key),
```

That is the only fixture change. `recovery_key` is already derived from test scalar
73 and its public key is the actual reservation input. Do not expose a fake run,
candidate, verified registration, proof verdict or alternate custody object. Keep
the yield before all old fixture reservation/candidate seeding. The candidate
credential's independent test key is derived from scalar 79 inside the module.

## Complete proposed test module

All top-level imports below already exist. The missing candidate-service import is
delayed until `_candidate_service` is called in a test body, preserving genuine
fixture setup/teardown for the initial behavioral RED. The signer independently
spells the adopted candidate proof wire contract from
`owner-lockout-candidate-proof-delta.md`; it does not import a future proof helper or
manufacture a verification result. The request contains only `run_id`, the actual
attestation DTO and the signed proof; trusted scope must be recovered from SQL.

```python
from __future__ import annotations

import base64
import hashlib
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_proof import RecoveryRequestProof
from tuntun_core.services.auth.owner_lockout_records import replacement_parameters
from tuntun_core.services.auth.webauthn import (
    WebAuthnCeremonyRejected,
    WebAuthnCeremonyVerifier,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_reservation import (
    _read_reserved_bundle,
    _reserve,
)
from tests.integration.storage.test_production_owner_passkeys import (
    _cose_p256_public_key,
    _registration_attestation,
)
from tests.owner_lockout_support import _canonical_await, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_CREDENTIAL_BYTES = b"genuine-owner-lockout-candidate-attestation"
_PROOF_DOMAIN = b"tuntun.owner-lockout.candidate-proof.v1\x00"
_ATTESTATION_DOMAIN = b"tuntun.owner-lockout.attestation-request.v1\x00"


def _candidate_service(case):
    from tuntun_core.services.auth.owner_lockout_candidate import OwnerLockoutCandidateService

    return OwnerLockoutCandidateService(
        case.factory,
        case.clock,
        case.scope_authority,
        case.authenticator,
        case.relying_party,
        binding_root=case.binding_root,
        binding_key_id=case.binding_key_id,
    )


async def _verify_candidate(case, run_id, attestation, proof):
    return await _canonical_await(
        case.factory,
        _candidate_service(case).verify_candidate(
            run_id, attestation=attestation, proof=proof
        ),
    )


def _attestation(reserved, *, challenge=None):
    assert reserved.challenge is not None
    private = ec.derive_private_key(79, ec.SECP256R1())
    return _registration_attestation(
        private_key=private,
        challenge=reserved.challenge.challenge_bytes if challenge is None else challenge,
        credential_id=_CREDENTIAL_BYTES,
    )


def _candidate_proof(case, run, attestation):
    key = case.recovery_private_key
    public_jwk = _public_jwk(key)
    assert public_jwk == case.recovery_public_jwk
    assert public_jwk == run.reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8")
    raw = canonical_bytes(attestation)
    payload = canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.candidate-proof.v1",
            "action": "verify_candidate",
            "run_id": str(run.run_id),
            "reservation_commitment": case.authenticator.commitment(
                "auth.owner-lockout.reservation.v1", run.reservation.canonical()
            ),
            "recovery_key_sha256": hashlib.sha256(public_jwk).hexdigest(),
            "attestation_request_sha256": hashlib.sha256(_ATTESTATION_DOMAIN + raw).hexdigest(),
            "issued_at": int(case.clock.now().timestamp()),
        }
    )
    der = key.sign(_PROOF_DOMAIN + payload, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _closed_allocations(custody, start, states):
    allocated = [original for original, _ in custody["originals"][start:]]
    assert len(allocated) == len(states)
    for original, state in zip(allocated, states, strict=True):
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.state == state
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
    return allocated


async def _read_candidate(case, produced):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(produced.run_id)
            assert run.binding is not None
            target = await original.owner_lockout.require_factor_target_in_uow(
                run.run_id, run.binding, now=case.clock.now()
            )
            assert target == run
            challenge = await original.owner_lockout.require_reservation_bundle_in_uow(
                run, now=case.clock.now()
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run, challenge

    return await _canonical_await(case.factory, read())


async def test_real_attestation_stages_only_exact_candidate_and_replacement_binding(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    prior, original_challenge, frozen_snapshot = await _read_reserved_bundle(case, reserved)
    assert prior.state == "reserved" and prior.revision == 1
    assert prior.candidate is prior.binding is prior.factors is prior.replacement is None
    assert frozen_snapshot.members
    before = dict(await case.snapshot())
    attestation = _attestation(reserved)
    case.clock.advance(1)
    verified_at = utc_storage(case.clock.now())
    proof = _candidate_proof(case, prior, attestation)
    custody = owner_custody_for(case.factory)
    real_bind = _ClosedEnrollmentLease.bind_original
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    bound, genuine = [], []

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    def verify(verifier, *, attestation, expected_challenge, expected_user_handle):
        # The actual preflight original is positively closed before cryptographic work.
        assert len(bound) == 1
        preflight = bound[0][1]
        assert preflight.transaction_outcome.state == "rolled_back"
        assert preflight.transaction_outcome.exit_complete and preflight.terminal_release_complete
        assert expected_challenge == original_challenge.challenge_bytes
        assert expected_user_handle == base64.b64decode(prior.reservation.user_handle_b64)
        result = real_verify(
            verifier,
            attestation=attestation,
            expected_challenge=expected_challenge,
            expected_user_handle=expected_user_handle,
        )
        assert result.user_verified and result.credential_id == _CREDENTIAL_BYTES
        genuine.append(result)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        allocation_start = len(custody["originals"])
        result = await _verify_candidate(case, prior.run_id, attestation, proof)
    originals = _closed_allocations(custody, allocation_start, ("rolled_back", "committed"))
    assert [original for _, original in bound] == originals
    assert bound[0][0] is bound[1][0]
    assert len(genuine) == 1

    # Independent authenticated SQL readback also exercises the existing factor target.
    run, challenge = await _read_candidate(case, result)
    assert run == result
    assert run.state == "candidate_verified" and run.revision == 2
    assert run.reservation == prior.reservation
    assert run.scope == prior.scope == case.scope
    assert run.factors is run.replacement is run.closed_at is run.close_reason is None
    assert run.updated_at == verified_at
    candidate, verified = run.candidate, genuine[0]
    assert candidate is not None and run.binding is not None
    assert candidate.run_id == str(run.run_id)
    assert candidate.reservation_commitment == case.authenticator.commitment(
        "auth.owner-lockout.reservation.v1", prior.reservation.canonical()
    )
    assert base64.b64decode(candidate.credential_id_bytes_b64) == verified.credential_id
    assert candidate.credential_id_sha256 == hashlib.sha256(verified.credential_id).hexdigest()
    assert base64.b64decode(candidate.public_key_cose_b64) == verified.public_key_cose
    assert verified.public_key_cose == _cose_p256_public_key(
        ec.derive_private_key(79, ec.SECP256R1())
    )
    assert candidate.public_key_sha256 == hashlib.sha256(verified.public_key_cose).hexdigest()
    assert candidate.initial_sign_count == verified.sign_count == 0
    assert candidate.transports == verified.transports == attestation.transports
    assert candidate.aaguid == verified.aaguid
    assert candidate.attestation_format == verified.attestation_format == "none"
    assert candidate.device_type == verified.device_type
    assert candidate.backed_up == verified.backed_up
    assert candidate.user_handle_b64 == prior.reservation.user_handle_b64
    assert candidate.rp_id == prior.reservation.rp_id
    assert candidate.origin == prior.reservation.origin
    assert candidate.capability == "owner_admin" and candidate.credential_version == 1
    assert candidate.registration_challenge_id == str(original_challenge.id)
    assert candidate.registration_challenge_sha256 == original_challenge.challenge_sha256.hex()
    assert candidate.attestation_request_commitment == case.authenticator.commitment(
        "auth.owner-lockout.attestation-request.v1", canonical_bytes(attestation)
    )
    assert candidate.verified_at == verified_at
    assert candidate.expires_at == prior.reservation.expires_at
    assert challenge == original_challenge and challenge.consumed_at is None

    prepare = OwnerLockoutChallengeVerifier(
        binding_root=case.binding_root, binding_key_id=case.binding_key_id
    ).require_binding(
        original_challenge.binding_json,
        original_challenge.binding_hmac_key_id,
        original_challenge.binding_hmac,
    )
    assert run.binding == prepare.model_copy(
        update={
            "action_name": "credential.owner_lockout.replace",
            "parameter_commitment": case.authenticator.parameter_commitment(
                replacement_parameters(prior.reservation, candidate)
            ),
        }
    )
    assert run.binding.resource_id == UUID(prior.reservation.reserved_credential_id)
    after = dict(await case.snapshot())
    assert after.keys() == before.keys()
    assert len(before["owner_lockout_runs"]) == len(after["owner_lockout_runs"]) == 1
    assert after["owner_lockout_runs"] != before["owner_lockout_runs"]
    for table in before:
        if table != "owner_lockout_runs":
            assert after[table] == before[table]


async def test_exact_candidate_replay_preserves_first_stage_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    first_proof = _candidate_proof(case, reserved.run, attestation)
    first = await _verify_candidate(case, reserved.run.run_id, attestation, first_proof)
    assert first.candidate is not None and first.binding is not None
    before = await case.snapshot()
    case.clock.advance(1)
    replay_proof = _candidate_proof(case, first, attestation)
    assert replay_proof.payload != first_proof.payload
    custody = owner_custody_for(case.factory)

    def must_not_verify_again(*args, **kwargs):
        raise AssertionError("exact candidate replay must use its authenticated stored commitment")

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", must_not_verify_again)
        allocation_start = len(custody["originals"])
        replay = await _verify_candidate(case, first.run_id, attestation, replay_proof)
    _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert replay == first
    assert replay.candidate.canonical() == first.candidate.canonical()
    assert canonical_bytes(replay.binding) == canonical_bytes(first.binding)
    assert replay.updated_at == first.updated_at
    assert replay.reservation.expires_at == first.reservation.expires_at
    assert replay.factors is replay.replacement is None
    stored, challenge = await _read_candidate(case, replay)
    assert stored == first and challenge == reserved.challenge
    assert await case.snapshot() == before


async def test_correctly_signed_wrong_challenge_attestation_is_rejected_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    assert reserved.challenge is not None
    expected = reserved.challenge.challenge_bytes
    other_challenge = bytes([expected[0] ^ 1]) + expected[1:]
    attestation = _attestation(reserved, challenge=other_challenge)
    user_handle = base64.b64decode(reserved.run.reservation.user_handle_b64)
    # This is a real well-formed UV registration for a different challenge.
    actual = WebAuthnCeremonyVerifier(case.relying_party).verify_registration(
        attestation=attestation,
        expected_challenge=other_challenge,
        expected_user_handle=user_handle,
    )
    assert actual.user_verified and actual.credential_id == _CREDENTIAL_BYTES
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    reached, rejected = [], []

    def verify(verifier, *, attestation, expected_challenge, expected_user_handle):
        allocated = _closed_allocations(custody, allocation_start, ("rolled_back",))
        assert expected_challenge == expected
        assert expected_user_handle == user_handle
        reached.append(allocated[0])
        try:
            return real_verify(
                verifier,
                attestation=attestation,
                expected_challenge=expected_challenge,
                expected_user_handle=expected_user_handle,
            )
        except WebAuthnCeremonyRejected as error:
            rejected.append(error)
            raise

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        allocation_start = len(custody["originals"])
        with pytest.raises(WebAuthnCeremonyRejected, match="^challenge$") as caught:
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    allocated = _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert reached == allocated
    assert rejected == [caught.value]
    assert await case.snapshot() == before
    stored, challenge, _ = await _read_reserved_bundle(case, reserved)
    assert stored == reserved.run and challenge == reserved.challenge
    assert stored.candidate is stored.binding is stored.factors is stored.replacement is None
```

## Oracle boundaries and handoff

The positive case delegates to the genuine `WebAuthnCeremonyVerifier` and compares
the persisted candidate against its actual output, not a synthetic
`VerifiedWebAuthnRegistration`. This is valid software-generated `none`
attestation, as requested by the real stored options; it is not evidence of a
native authenticator or installed/user-facing ceremony. The invalid DTO succeeds
under its own challenge before it is correctly signed, then the production call
must reject that same DTO under the SQL challenge.

The readback uses existing authenticated readers: `load_in_uow`, the factor target
consumer, and the live reservation/challenge consumer. The frozen snapshot table,
challenge rows, canonical credentials, local credentials, grants, presence,
audit/session/approval data and all other actual tables must remain exactly equal;
only the existing run row advances from reserved/1 to candidate_verified/2. No
factor verifier/producer or canonical credential insertion is invoked by a test.

The allocation checks occur before independent observations: success has exactly
one closed preflight and one committed final original bound to the same real
closed-enrollment lease; replay and invalid attestation have exactly one closed
read original. The preflight terminal check happens inside the genuine verifier
wrapper, before its delegation. Existing `_canonical_await`, `owner_original` and
fixture cleanup remain responsible for actual native custody; no ad hoc cleanup,
new factory, raw unmanaged SQL connection or seeded candidate is introduced.

The replay tripwire expresses the adopted fast replay path: authenticate the stored
candidate request commitment, check the fresh proof against the identical DTO, and
return that immutable stage without rerunning registration or opening a writer.
Proof changes refresh only `issued_at`, not candidate material or deadlines.

Initial RED is expected at the delayed missing service import, once ROOT applies
the one-field fixture addition and this module. ROOT owns implementation, running,
formatting and interpreting all evidence. No test result or whole-project
completion is claimed by this artifact.
