# Login writer: four native boundary cases

2026-09-24. Source-only complete module for
`tests/integration/storage/test_owner_lockout_login_boundaries.py`, based on Task2
of `owner-lockout-login-plan.md` and the applied initial login helpers. No Python
edit/import/runtime/test, Git, network, native authentication or cleanup was done.
The single parameterized clock test gives two cases; cancellation and lost reply
give the other two. No fixture additions are needed.

```python
from __future__ import annotations

import asyncio
import base64
import hashlib
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.auth.owner_lockout_records import parse_login_evidence_columns
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_candidate import _closed_allocations
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.integration.storage.test_owner_lockout_login import (
    _LOGIN_COLUMNS,
    _normal_login_request,
    _only_normal_login_changes,
)
from tests.owner_lockout_support import _canonical_await, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _prepared_login(case, monkeypatch):
    finished, _ = await _actual_replacement(case, monkeypatch)
    assert finished.candidate is not None
    service = case.make_owner_login()
    key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(key) != case.recovery_public_jwk
    request, challenge = await _normal_login_request(
        case.factory,
        case.clock,
        service,
        credential_bytes=base64.b64decode(finished.candidate.credential_id_bytes_b64),
        user_handle=base64.b64decode(finished.candidate.user_handle_b64),
        credential_private=ec.derive_private_key(79, ec.SECP256R1()),
        session_proof_private=key,
        sign_count=1,
    )
    return finished, service, key, request, challenge


async def _evidence_in_uow(original, case, run, session_id):
    packed = await original.run_sync(
        lambda tx: tuple(
            tx.exec_driver_sql(
                "SELECT admin_session_id,run_id,login_challenge_id,session_proof_key_sha256,"
                "authenticated_at,evidence_json,integrity_key_id,integrity_hmac "
                "FROM owner_lockout_login_evidence WHERE admin_session_id=?",
                (str(session_id),),
            ).one()
        )
    )
    return parse_login_evidence_columns(
        dict(zip(_LOGIN_COLUMNS, packed, strict=True)), run, case.authenticator
    )


async def _record_and_read(real_record, recorder, original, lease, case, **kwargs):
    evidence = await real_record(recorder, original, lease, **kwargs)
    assert evidence is not None
    assert lease._original is original
    assert kwargs["run"].state == "replacement_committed"
    assert evidence.admin_session_id == str(kwargs["principal"].admin_session_id)
    assert evidence.login_challenge_id == str(kwargs["challenge"].id)
    readback = await _evidence_in_uow(
        original, case, kwargs["run"], kwargs["principal"].admin_session_id
    )
    assert readback.canonical() == evidence.canonical()
    return evidence


def _only_rate_admission_survives(before, after):
    assert after.keys() == before.keys()
    assert after["webauthn_rate_limits"] != before["webauthn_rate_limits"]
    for table in before:
        if table != "webauthn_rate_limits":
            assert after[table] == before[table]


@pytest.mark.parametrize(
    ("boundary", "denial"),
    [
        ("regression", "owner_lockout_login_clock_regressed"),
        ("challenge_expiry", "owner_lockout_login_authority_expired"),
    ],
)
async def test_final_login_clock_failure_after_real_record_rolls_back_session_and_evidence(
    lockout_case, monkeypatch, boundary, denial
):
    from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder

    case = lockout_case
    finished, service, _, request, challenge = await _prepared_login(case, monkeypatch)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_login_evidence"] == ()
    custody = owner_custody_for(case.factory)
    real_now = case.clock.now
    real_produce = service._produce_login_in_uow
    real_record = OwnerLockoutLoginRecorder.record_login_in_uow
    offset, produced, recorded = timedelta(), [], []

    async def produce(*args, **kwargs):
        result = await real_produce(*args, **kwargs)
        produced.append(result)
        # Actual session/challenge/counter writes have happened. Make evidence
        # observation later than principal.authenticated_at before the callback.
        case.clock.advance(1)
        return result

    async def record(recorder, original, lease, **kwargs):
        nonlocal offset
        evidence = await _record_and_read(
            real_record, recorder, original, lease, case, **kwargs
        )
        principal = kwargs["principal"]
        assert kwargs["run"] == finished
        assert kwargs["now"] == principal.authenticated_at + timedelta(seconds=1)
        recorded.append((original, evidence))
        if boundary == "regression":
            offset = -timedelta(microseconds=500_000)
            assert principal.authenticated_at < real_now() + offset < kwargs["now"]
        else:
            assert challenge.expires_at < principal.idle_expires_at
            assert challenge.expires_at < principal.absolute_expires_at
            offset = challenge.expires_at - real_now()
            assert real_now() + offset == challenge.expires_at
        return evidence

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(service, "_produce_login_in_uow", produce)
        patch.setattr(OwnerLockoutLoginRecorder, "record_login_in_uow", record)
        allocation_start = len(custody["originals"])
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    originals = _closed_allocations(
        custody, allocation_start, ("committed", "rolled_back", "rolled_back")
    )
    assert len(produced) == len(recorded) == 1
    assert recorded[0][0] is originals[2]
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_rate_admission_survives(before, after)


async def test_actual_task_cancellation_after_real_login_evidence_insert_rolls_back(
    lockout_case, monkeypatch
):
    from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder

    case = lockout_case
    _, service, _, request, _ = await _prepared_login(case, monkeypatch)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    real_record = OwnerLockoutLoginRecorder.record_login_in_uow
    recorded = []

    async def record(recorder, original, lease, **kwargs):
        evidence = await _record_and_read(
            real_record, recorder, original, lease, case, **kwargs
        )
        task = asyncio.current_task()
        assert task is not None
        assert any(
            actual is original and owner is task for actual, owner in custody["originals"]
        )
        recorded.append((original, evidence))
        task.cancel()
        await asyncio.Event().wait()
        raise AssertionError("actual login worker cancellation was swallowed")

    with monkeypatch.context() as patch:
        patch.setattr(OwnerLockoutLoginRecorder, "record_login_in_uow", record)
        allocation_start = len(custody["originals"])
        with pytest.raises(asyncio.CancelledError):
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    originals = _closed_allocations(
        custody, allocation_start, ("committed", "rolled_back", "rolled_back")
    )
    assert len(recorded) == 1 and recorded[0][0] is originals[2]
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_rate_admission_survives(before, after)


async def test_lost_actual_login_commit_reply_preserves_primary_without_automatic_observer(
    lockout_case, monkeypatch
):
    from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder

    case = lockout_case
    finished, service, key, request, challenge = await _prepared_login(case, monkeypatch)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    real_produce = service._produce_login_in_uow
    real_record = OwnerLockoutLoginRecorder.record_login_in_uow
    real_commit = UnitOfWork.commit
    produced, recorded, committed = [], [], []
    primary = RuntimeError("synthetic_login_commit_reply_lost")

    async def produce(*args, **kwargs):
        result = await real_produce(*args, **kwargs)
        produced.append(result)
        return result

    async def record(recorder, original, lease, **kwargs):
        evidence = await _record_and_read(
            real_record, recorder, original, lease, case, **kwargs
        )
        recorded.append((original, lease, evidence, kwargs["token_sha256"]))
        return evidence

    def commit(tx):
        real_commit(tx)
        if recorded and tx is recorded[0][0]._sync:
            committed.append(tx.transaction_outcome.state)
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(service, "_produce_login_in_uow", produce)
        patch.setattr(OwnerLockoutLoginRecorder, "record_login_in_uow", record)
        patch.setattr(UnitOfWork, "commit", commit)
        allocation_start = len(custody["originals"])
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    assert caught.value is primary
    # No observer has allocated yet: this catches automatic unbound readback too.
    originals = _closed_allocations(
        custody, allocation_start, ("committed", "rolled_back", "committed")
    )
    assert len(produced) == len(recorded) == 1
    writer, lease, inserted, token_hash = recorded[0]
    assert writer is originals[2] and lease._original is writer
    assert committed == ["committed"]
    principal, token, nonce = produced[0]
    assert token_hash == hashlib.sha256(token.encode("ascii")).digest()
    assert inserted.admin_session_id == str(principal.admin_session_id)
    proof_jwk = _public_jwk(key)

    def durable_links(tx):
        session = tuple(
            tx.exec_driver_sql(
                "SELECT p.admin_session_id,p.proof_public_key_p256_jwk_json,"
                "p.current_nonce_sha256,p.issued_at,p.revoked_at,"
                "s.authenticated_at,s.revoked_at,a.credential_id,a.credential_version "
                "FROM loopback_session_proofs AS p "
                "JOIN admin_sessions AS s ON s.id=p.admin_session_id "
                "JOIN webauthn_session_authorities AS a ON a.admin_session_id=s.id "
                "WHERE p.token_sha256=?",
                (token_hash,),
            ).one()
        )
        consumed = tuple(
            tx.exec_driver_sql(
                "SELECT purpose,challenge_sha256,consumed_at FROM webauthn_challenges WHERE id=?",
                (str(challenge.id),),
            ).one()
        )
        return session, consumed

    async def observe():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(finished.run_id)
            assert run == finished
            assert run.state == "replacement_committed" and run.revision == 4
            assert run.candidate is not None
            evidence = await _evidence_in_uow(
                original, case, run, principal.admin_session_id
            )
            assert evidence.canonical() == inserted.canonical()
            assert evidence.session_proof_key_sha256 == hashlib.sha256(proof_jwk).hexdigest()
            session, consumed = await original.run_sync(durable_links)
            timestamp = utc_storage(principal.authenticated_at)
            assert session == (
                str(principal.admin_session_id),
                proof_jwk,
                hashlib.sha256(nonce.encode("ascii")).digest(),
                timestamp,
                None,
                timestamp,
                None,
                evidence.replacement_credential_id,
                1,
            )
            assert consumed == ("login", challenge.challenge_sha256, timestamp)
            credential = await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                bytes.fromhex(run.candidate.credential_id_sha256), now=case.clock.now()
            )
            assert credential.sign_count == 1
            assert credential.last_used_at == principal.authenticated_at
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return evidence

    observation_start = len(custody["originals"])
    observed = await _canonical_await(case.factory, observe())
    _closed_allocations(custody, observation_start, ("rolled_back",))
    assert observed.canonical() == inserted.canonical()
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_normal_login_changes(before, after, added_evidence=1)
```

## Precise boundaries

- Baselines are captured after real ordinary options creation and its canonical
  challenge observation. Every failing verification is therefore permitted to
  retain only its real committed rate-admission write. All challenge consumption,
  counter changes, new session/authority/proof rows and login evidence must roll
  back together. No rate row is manually reset or deleted.
- `_record_and_read` delegates the actual recorder and authenticates its actual
  in-writer eight-column evidence row before injecting anything. It never supplies
  candidate/evidence/verifier output or substitutes an insert result.
- Both timing variants advance after the actual session producer, making the
  evidence observation later than `principal.authenticated_at`. Regression then
  stays after authentication but before that evidence observation. Expiry is the
  actual ordinary login challenge's exact expiry, checked to precede the actual
  session deadlines; it is not the already completed recovery reservation deadline.
- Actual cancellation targets the custody-owned verification worker, not a manually
  raised `CancelledError`. The existing canonical worker settling and lease cleanup
  must establish terminal rollback before any independent observation.
- The lost-reply hook commits natively first, selects only the original captured
  by the genuine recorder, and raises the same primary object. The exact three
  allocations are checked before observers: committed rate writer, rolled-back
  WebAuthn preflight, committed final writer. An automatic readback/retry would add
  an allocation and fail. Explicit observation uses a new accepted rollback reader
  and only the genuine producer's already captured IDs/token hash/material; no
  successful response DTO is fabricated after the lost reply.

This is a four-case internal writer boundary proposal, not a new policy matrix or
transport recovery/DPoP qualification design. ROOT owns copying, formatting and
running it. No runtime or whole-project completion claim is made.
