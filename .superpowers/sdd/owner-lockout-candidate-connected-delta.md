# One connected internal native case (source-only proposal)

Yes. The current `reservation_inputs` branch of `tests/owner_lockout_support.py`
returns before its synthetic reservation/candidate insertion block. It already
exposes the same factory, authenticated closed scope, genuine scoped
`RecoveryService`, PIN and presence services, relying party, record
authenticator, binding key, and actual recovery signing key. The new candidate
service returns the authenticated run and its exact replacement binding, which
the existing factor producer and finish committer consume without an adapter.

This is a proposed, unexecuted test, not evidence of passing integration. It
does not change the existing broad fixture, its default synthetic candidate
path, production policy, or public/installed readiness boundary.

## Only necessary fixture exposure

Add this one field to the existing `reservation_inputs` `SimpleNamespace`;
all referenced imports and objects already exist in that fixture. Constructing
the committer allocates no original. Do not expose raw key material or create
another factory, authority, or recovery service.

```python
committer=OwnerLockoutReplacementCommitter(
    factory,
    clock,
    scope_authority,
    services.authentication,
    OwnerLockoutFinishProofVerifier(),
    AsyncAuditLedger(audit_chain),
    PrivateCommitmentService(keys.audit_payload),
),
```

No new fixture PIN/code IDs are required: the authenticated recorded run
identifies the consumed factors, and the retained-factor read below selects
this owner's three real bootstrap PIN/recovery rows. No synthetic run,
candidate, reservation, binding, challenge, audit receipt, or factor evidence
is inserted by this test.

## Proposed single test module

Suggested location:
`tests/integration/storage/test_owner_lockout_candidate_connected.py`.
Reuse current candidate/reservation helpers rather than duplicating their
proof encoders or introducing another test matrix. The verifier observation
below delegates to the real verifier; it does not replace its result.

```python
from __future__ import annotations

import base64
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.services.auth.local_presence import LocalConsoleObservation
from tuntun_core.services.auth.owner_lockout_proof import (
    RecoveryRequestProof,
    finish_proof_payload,
)
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_candidate import (
    _attestation,
    _candidate_proof,
    _closed_allocations,
    _read_candidate,
    _verify_candidate,
)
from tests.integration.storage.test_owner_lockout_reservation import (
    _read_reserved_bundle,
    _reserve,
)
from tests.integration.storage.test_owner_recovery_runtime import OWNER_ID, PIN, RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _finish_proof(case, recorded):
    payload = finish_proof_payload(
        recorded.finish_proof_scope(), int(case.clock.now().timestamp())
    )
    signature = case.recovery_private_key.sign(
        b"tuntun.owner-lockout.finish-proof.v1\x00" + payload,
        ec.ECDSA(hashes.SHA256()),
    )
    r, s = decode_dss_signature(signature)
    return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


async def _read_connected(case, run_id, *, finished=None):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(run_id)
            if finished is None:
                assert run.state == "factors_consumed" and run.revision == 3
                await original.owner_lockout.require_factors_and_challenge_in_uow(
                    run, now=case.clock.now()
                )
            else:
                assert run.state == "replacement_committed" and run.revision == 4
                assert run.candidate is not None and run.replacement is not None
                assert await original.owner_lockout.require_committed_effects_in_uow(
                    run
                ) == finished
                canonical = (
                    await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                        bytes.fromhex(run.candidate.credential_id_sha256),
                        now=case.clock.now(),
                    )
                )
                assert canonical == run.candidate.canonical_record(
                    run.reservation, parse_utc_storage(run.replacement.committed_at)
                )
            retained = await original.run_sync(
                lambda tx: tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT * FROM auth_credentials WHERE subject_id=? "
                        "AND factor IN ('pin','recovery') ORDER BY id",
                        (run.reservation.owner_subject_id,),
                    ).fetchall()
                )
            )
            assert len(retained) == 3
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run, retained

    return await _canonical_await(case.factory, read())


async def test_actual_reserve_candidate_factors_and_finish_are_connected(lockout_case, monkeypatch):
    case = lockout_case
    custody = owner_custody_for(case.factory)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_runs"] == ()
    assert before["owner_lockout_retirement_snapshots"] == ()
    assert before["owner_lockout_retirement_receipts"] == ()

    # Real reservation captures prior authority before inserting its own challenge.
    start = len(custody["originals"])
    reserved = await _reserve(case, uuid4())
    _closed_allocations(custody, start, ("committed",))
    prior, challenge, snapshot = await _read_reserved_bundle(case, reserved)
    assert prior.state == "reserved" and prior.revision == 1
    assert prior.candidate is prior.binding is prior.factors is prior.replacement is None
    assert snapshot.members
    assert prior.reservation.recovery_generation_before == 1
    assert prior.reservation.recovery_generation_after == 2

    case.clock.advance(1)
    attestation = _attestation(reserved)
    proof = _candidate_proof(case, prior, attestation)
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    genuine = []

    def verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        genuine.append(result)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        start = len(custody["originals"])
        produced = await _verify_candidate(case, prior.run_id, attestation, proof)
    _closed_allocations(custody, start, ("rolled_back", "committed"))
    assert len(genuine) == 1 and genuine[0].user_verified
    staged, still_open = await _read_candidate(case, produced)
    assert staged == produced
    assert staged.state == "candidate_verified" and staged.revision == 2
    assert staged.reservation == prior.reservation and still_open == challenge
    assert staged.candidate is not None and staged.binding is not None
    assert staged.binding.action_name == "credential.owner_lockout.replace"
    assert base64.b64decode(staged.candidate.credential_id_bytes_b64) == genuine[0].credential_id
    assert base64.b64decode(staged.candidate.public_key_cose_b64) == genuine[0].public_key_cose

    # Existing genuine producers consume the exact candidate-produced binding.
    pin_challenge = await _canonical_await(
        case.factory,
        case.services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=staged.binding,
            requested_assurance=AssuranceLevel.PIN_VERIFIED,
        )),
    )
    pin = await _canonical_await(
        case.factory,
        case.services.authentication.verify(AuthenticationResponse(
            challenge_id=pin_challenge.challenge_id,
            response=PIN,
            occurred_at=case.clock.now(),
        )),
    )
    presence = await _canonical_await(
        case.factory,
        case.services.local_presence.issue(LocalConsoleObservation(
            interactive=True,
            remote=False,
            ssh_connection=False,
            os_user_confirmed=True,
            login_session_id="synthetic-connected-lockout-console",
        ), staged.binding),
    )
    start = len(custody["originals"])
    recovery = await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            pin.grant_id, RECOVERY_CODE, presence, staged.binding,
            owner_lockout_run_id=staged.run_id,
        ),
    )
    _closed_allocations(custody, start, ("rolled_back", "committed"))
    recorded, retained = await _read_connected(case, staged.run_id)
    assert recorded.reservation == prior.reservation
    assert recorded.candidate == staged.candidate and recorded.binding == staged.binding
    assert recorded.factors is not None and recorded.replacement is None
    assert recorded.factors.pin_grant_id == str(pin.grant_id)
    assert recorded.factors.presence_receipt_id == str(presence.receipt_id)
    assert recorded.factors.recovery_grant_id == str(recovery.grant_id)
    assert recorded.factors.consumed_at == utc_storage(recovery.issued_at)
    assert recorded.factors.recovery_grant_expires_at == utc_storage(recovery.expires_at)

    case.clock.advance(1)
    start = len(custody["originals"])
    result = await _canonical_await(
        case.factory, case.committer.finish(recorded.run_id, _finish_proof(case, recorded))
    )
    _closed_allocations(custody, start, ("committed",))
    finished, still_retained = await _read_connected(case, recorded.run_id, finished=result)
    assert finished.scope == recorded.scope == case.scope
    assert finished.reservation == recorded.reservation
    assert finished.candidate == recorded.candidate and finished.binding == recorded.binding
    assert finished.factors == recorded.factors and still_retained == retained
    assert finished.replacement is not None
    assert finished.replacement.recovery_generation_after == 2
    assert result.replacement_credential_id == UUID(prior.reservation.reserved_credential_id)
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert len(after["owner_lockout_runs"]) == 1
    assert len(after["owner_lockout_retirement_snapshots"]) == 1
    assert len(after["owner_lockout_retirement_receipts"]) == 1
    assert len(after["webauthn_credentials"]) == len(before["webauthn_credentials"]) + 1
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
```

`_read_connected` deliberately authenticates factor evidence before finish and
committed effects after finish: the pending-factor reader is not valid after
the committer retires the grants/challenge. Comparing the persisted canonical
credential avoids the detached-return equality problem previously encountered
in the reservation tests. The successful finish's effects reader authenticates
the frozen retirement set, actual receipt/audit, epoch, challenge consumption,
and replacement row; it is not just a row-count assertion.

## Custody and evidence boundary

The four operation allocation oracles are checked immediately, before adding
observation originals: reserve `committed`; candidate `rolled_back, committed`;
recovery `rolled_back, committed`; finish `committed`. PIN and presence also use
the existing tracked/settled `_canonical_await`, without guessed allocation
counts. Every independent read explicitly rolls back and positively checks
exit/release. No new task orchestration, timeout, cancellation or cleanup
mechanism is introduced. Only the fixture clock advances, by two seconds.

This one case would supply connected internal native path coverage from real
reservation through actual candidate/factor/finish producers. Attestation and
console observation remain controlled fixture inputs, with actual WebAuthn
validation and actual P-256 candidate/finish request signatures; this is not
physical authenticator or native console evidence. It neither produces nor
claims public recovery transport, normal replacement login, first DPoP,
family-writer qualification, installed DB/OS operation, or overall readiness.
ROOT must implement the small exposure/test and obtain native verification
before claiming connected coverage.
