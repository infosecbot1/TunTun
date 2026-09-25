# Candidate staging: finite executable boundary tests

2026-09-24. Source-only proposal against the applied initial candidate test helpers,
the actual candidate proof module, and ROOT's complete coordinator/repository
drafts. Proposed target:
`tests/integration/storage/test_owner_lockout_candidate_boundaries.py`.

This module covers only the five requested categories: changed-DTO replay, invalid
proof before attestation, final expiry/regression after real staging, real task
cancellation after staging, and a real committed write with a lost reply followed
by explicit authenticated retry. Expiry/regression share one parameterized test.
No fixture additions are needed beyond the already applied initial candidate
fixture field. No Python edits, imports, runtime or tests were performed here.

```python
from __future__ import annotations

import asyncio
import base64
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.auth_dtos import PasskeyRegistrationApi
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.owner_lockout_candidate_proof import (
    OwnerLockoutCandidateProofVerifier,
    candidate_proof_scope,
)
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for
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

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _no_registration(*args, **kwargs):
    raise AssertionError("this boundary must not invoke WebAuthn registration")


async def _no_stage(*args, **kwargs):
    raise AssertionError("authenticated candidate replay must not stage again")


async def _stage_and_read(real_stage, repository, observed, staged, *, now):
    result = await real_stage(repository, observed, staged, now=now)
    assert result.state == "candidate_verified" and result.revision == 2
    assert result.run_id == observed.run_id
    assert result.candidate is not None and result.binding is not None
    assert result.factors is result.replacement is None
    assert await repository.load_in_uow(observed.run_id) == result
    return result


async def test_changed_attestation_replay_with_valid_fresh_proof_cannot_replace_candidate(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    assert reserved.challenge is not None
    attestation = _attestation(reserved)
    first = await _verify_candidate(
        case,
        reserved.run.run_id,
        attestation,
        _candidate_proof(case, reserved.run, attestation),
    )
    assert first.candidate is not None
    case.clock.advance(1)
    changed = PasskeyRegistrationApi.model_validate_json(
        canonical_bytes(attestation.model_copy(update={"transports": ("usb",)})),
        strict=True,
    )
    assert canonical_bytes(changed) != canonical_bytes(attestation)
    # It is still genuine valid registration material for this SQL challenge.
    verified = WebAuthnCeremonyVerifier(case.relying_party).verify_registration(
        attestation=changed,
        expected_challenge=reserved.challenge.challenge_bytes,
        expected_user_handle=base64.b64decode(first.reservation.user_handle_b64),
    )
    assert verified.user_verified and verified.transports == ("usb",)
    proof = _candidate_proof(case, first, changed)
    OwnerLockoutCandidateProofVerifier().require_candidate(
        candidate_proof_scope(first.reservation, case.authenticator),
        changed,
        proof,
        now=case.clock.now(),
    )
    assert first.candidate.attestation_request_commitment != case.authenticator.commitment(
        "auth.owner-lockout.attestation-request.v1", canonical_bytes(changed)
    )
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", _no_registration)
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", _no_stage)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_candidate_request_mismatch$"):
            await _verify_candidate(case, first.run_id, changed, proof)
    _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert await case.snapshot() == before
    stored, challenge = await _read_candidate(case, first)
    assert stored == first and challenge == reserved.challenge


async def test_invalid_candidate_proof_denies_before_real_attestation_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    valid = _candidate_proof(case, reserved.run, attestation)
    scope = candidate_proof_scope(reserved.run.reservation, case.authenticator)
    OwnerLockoutCandidateProofVerifier().require_candidate(
        scope, attestation, valid, now=case.clock.now()
    )
    invalid = replace(valid, signature=bytes(64))
    assert invalid.payload == valid.payload
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_require = OwnerLockoutCandidateProofVerifier.require_candidate
    rejected = []

    def require(verifier, actual_scope, actual_attestation, proof, *, now):
        assert actual_scope == scope
        assert canonical_bytes(actual_attestation) == canonical_bytes(attestation)
        assert proof is invalid
        try:
            return real_require(verifier, actual_scope, actual_attestation, proof, now=now)
        except PermissionError as error:
            rejected.append(error)
            raise

    with monkeypatch.context() as patch:
        patch.setattr(OwnerLockoutCandidateProofVerifier, "require_candidate", require)
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", _no_registration)
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", _no_stage)
        allocation_start = len(custody["originals"])
        with pytest.raises(
            PermissionError, match="^owner_lockout_candidate_proof_signature_invalid$"
        ) as caught:
            await _verify_candidate(case, reserved.run.run_id, attestation, invalid)
    _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert rejected == [caught.value]
    assert await case.snapshot() == before
    stored, challenge, _ = await _read_reserved_bundle(case, reserved)
    assert stored == reserved.run and challenge == reserved.challenge


@pytest.mark.parametrize(
    ("boundary", "denial"),
    [
        ("expiry", "owner_lockout_original_deadline_elapsed"),
        ("regression", "owner_lockout_candidate_clock_regressed"),
    ],
)
async def test_final_clock_failure_after_actual_candidate_stage_rolls_back(
    lockout_case, monkeypatch, boundary, denial
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    started = case.clock.now()
    real_now = case.clock.now
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    real_stage = SqlOwnerLockoutRepository.stage_candidate_in_uow
    offset, genuine, staged_rows = timedelta(), [], []

    def verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        assert result.user_verified
        assert real_now() == started
        case.clock.advance(1)
        genuine.append(result)
        return result

    async def stage(repository, observed, staged, *, now):
        nonlocal offset
        result = await _stage_and_read(real_stage, repository, observed, staged, now=now)
        assert now == started + timedelta(seconds=1)
        assert parse_utc_storage(result.updated_at) == now
        staged_rows.append((repository._uow, result))
        expires = parse_utc_storage(result.reservation.expires_at)
        if boundary == "expiry":
            offset = expires - real_now()
            assert real_now() + offset == expires
        else:
            offset = -timedelta(microseconds=500_000)
            # A created-at/start-only guard would incorrectly accept this time.
            assert started < real_now() + offset < now
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", stage)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    originals = _closed_allocations(custody, allocation_start, ("rolled_back", "rolled_back"))
    assert len(genuine) == len(staged_rows) == 1
    assert staged_rows[0][0] is originals[1]
    assert await case.snapshot() == before
    stored, challenge, _ = await _read_reserved_bundle(case, reserved)
    assert stored == reserved.run and challenge == reserved.challenge


async def test_actual_task_cancellation_after_candidate_stage_rolls_back_original(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_stage = SqlOwnerLockoutRepository.stage_candidate_in_uow
    staged_originals = []

    async def stage(repository, observed, staged, *, now):
        await _stage_and_read(real_stage, repository, observed, staged, now=now)
        task = asyncio.current_task()
        assert task is not None
        assert any(original is repository._uow and owner is task for original, owner in custody["originals"])
        staged_originals.append(repository._uow)
        task.cancel()
        await asyncio.Event().wait()
        raise AssertionError("actual candidate task cancellation was swallowed")

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", stage)
        allocation_start = len(custody["originals"])
        with pytest.raises(asyncio.CancelledError):
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    originals = _closed_allocations(custody, allocation_start, ("rolled_back", "rolled_back"))
    assert staged_originals == [originals[1]]
    assert await case.snapshot() == before
    stored, challenge, _ = await _read_reserved_bundle(case, reserved)
    assert stored == reserved.run and challenge == reserved.challenge


async def test_lost_candidate_commit_reply_has_no_retry_and_explicit_retry_authenticates_stage(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    proof = _candidate_proof(case, reserved.run, attestation)
    before = dict(await case.snapshot())
    custody = owner_custody_for(case.factory)
    real_stage = SqlOwnerLockoutRepository.stage_candidate_in_uow
    real_commit = UnitOfWork.commit
    real_bind = _ClosedEnrollmentLease.bind_original
    real_bundle = SqlOwnerLockoutRepository.require_reservation_bundle_in_uow
    bound, staged_rows, committed = [], [], []
    primary = RuntimeError("synthetic_candidate_commit_reply_lost")

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    async def stage(repository, observed, staged, *, now):
        result = await _stage_and_read(real_stage, repository, observed, staged, now=now)
        staged_rows.append((repository._uow, result))
        return result

    def commit(tx):
        real_commit(tx)
        if staged_rows and tx is staged_rows[0][0]._sync:
            committed.append(tx.transaction_outcome.state)
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", stage)
        patch.setattr(UnitOfWork, "commit", commit)
        allocation_start = len(custody["originals"])
        with pytest.raises(RuntimeError) as caught:
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    assert caught.value is primary
    # Exact allocation delta is checked before any independent observer exists.
    originals = _closed_allocations(custody, allocation_start, ("rolled_back", "committed"))
    assert len(staged_rows) == 1 and staged_rows[0][0] is originals[1]
    assert [original for _, original in bound] == originals
    assert bound[0][0] is bound[1][0]
    assert committed == ["committed"]
    stored_stage = staged_rows[0][1]
    assert stored_stage.candidate is not None and stored_stage.binding is not None

    durable = dict(await case.snapshot())
    assert durable.keys() == before.keys()
    assert len(durable["owner_lockout_runs"]) == len(before["owner_lockout_runs"]) == 1
    assert durable["owner_lockout_runs"] != before["owner_lockout_runs"]
    for table in before:
        if table != "owner_lockout_runs":
            assert durable[table] == before[table]
    case.clock.advance(1)
    replay_proof = _candidate_proof(case, stored_stage, attestation)
    authenticated = []

    async def bundle(repository, run, *, now):
        challenge = await real_bundle(repository, run, now=now)
        assert run.canonical() == stored_stage.canonical()
        authenticated.append((repository._uow, run.run_id, challenge.id))
        return challenge

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "require_reservation_bundle_in_uow", bundle)
        patch.setattr(SqlOwnerLockoutRepository, "stage_candidate_in_uow", _no_stage)
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", _no_registration)
        retry_start = len(custody["originals"])
        replay = await _verify_candidate(case, stored_stage.run_id, attestation, replay_proof)
    retry_original = _closed_allocations(custody, retry_start, ("rolled_back",))[0]
    assert reserved.challenge is not None
    assert authenticated == [(retry_original, stored_stage.run_id, reserved.challenge.id)]
    assert replay.canonical() == stored_stage.canonical()
    assert replay.updated_at == stored_stage.updated_at
    assert replay.candidate.expires_at == stored_stage.candidate.expires_at
    assert replay.factors is replay.replacement is None
    independently_loaded, challenge = await _read_candidate(case, replay)
    assert independently_loaded.canonical() == stored_stage.canonical()
    assert challenge == reserved.challenge
    assert dict(await case.snapshot()) == durable
```

## Why these injections remain genuine

`_stage_and_read` always awaits the real `stage_candidate_in_uow` and authenticates
the resulting SQL row inside its actual writer before any clock/cancellation/lost
reply injection. It never fabricates or edits a candidate, returned run or verified
registration. All success setup uses the actual reservation and candidate services.

The regression sample is later than the original request start but earlier than
the actual persisted staging timestamp, isolating the final observation fence.
The expiry sample is exactly the unchanged reservation expiry; the proof's
120-second inclusive skew remains valid, so the expected rejection is the actual
deadline code, not an accidental proof-skew error. The patched clock offset ends
before readback; the underlying fake clock advances only during real WebAuthn
verification, never via a backwards `advance` call.

Cancellation calls `cancel()` on the actual accepted-custody worker owning the
writer and awaits cancellation delivery; it does not manually raise a synthetic
`CancelledError`. Existing `_canonical_await` remains responsible for settling that
worker and proving release before fixture cleanup or observations.

The lost-reply hook executes real `UnitOfWork.commit()` first and then selects only
the actual synchronous original belonging to the genuine stage writer. The exact
two-original custody delta detects even an unbound automatic readback. Independent
observation and caller-driven retry occur after the patch ends. The explicit retry
must use the genuine stored-bundle authenticator, open exactly one rollback reader,
return the original full canonical stage and leave every table unchanged.

No cleanup shortcuts, seeded transitions, factor/credential insertions, public
transport tests or exhaustive proof/attestation matrix are added. ROOT owns copying,
formatting, executing and interpreting these tests; this artifact is not runtime
evidence or a claim of whole-project completion.
