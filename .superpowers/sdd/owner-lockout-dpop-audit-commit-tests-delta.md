# Two genuine DPoP audit/commit boundary cases

2026-09-24. Source-only ready-to-apply proposal. No Python source edits, imports,
runtime, tests, lint, Git, network, installed/native operation or cleanup occurred.
ROOT applies and verifies the code. Exactly **two** collected test cases are added;
no parametrization. These do not duplicate the disabled-composition, missing pending
evidence, final freshness-expiry or cancellation cases assigned to dpop_tests.

Apply the following complete module as
`tests/integration/storage/test_owner_lockout_dpop_audit_commit.py`. It reuses the
currently applied `test_owner_lockout_dpop.py` genuine producer/readback/proof helpers,
the established `_closed_allocations` custody assertions and the real-sync-commit
interruption pattern from `test_owner_lockout_login_boundaries.py`.

```python
from __future__ import annotations

import base64
import hashlib
import json
from datetime import timedelta
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_candidate import _closed_allocations
from tests.integration.storage.test_owner_lockout_dpop import (
    _QUALIFICATION_ACTION,
    _committed_qualification,
    _login,
    _only_proof_changes,
    _packed_row,
    _prepared_login,
    _proof_rows,
    _prove,
    _qualification_in_uow,
)
from tests.owner_lockout_support import _canonical_await, _canonical_old_dpop, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _request_hashes(request):
    encoded = request.proof.split(".")[1]
    payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    return (
        hashlib.sha256(request.token.encode("ascii")).digest(),
        hashlib.sha256(payload["jti"].encode("utf-8")).digest(),
    )


def _lease_exit_observer(real_exit, exits):
    def observe(lease, kind, error, traceback):
        original = lease._original
        outcome = original.transaction_outcome if original is not None else None
        before = (
            lease._positive in _POSITIVE_QUARANTINE,
            original is not None and original.terminal_release_complete,
            None if outcome is None else outcome.state,
            outcome is not None and outcome.exit_complete,
        )
        # Always run the real exit before any test assertion can fail.
        result = real_exit(lease, kind, error, traceback)
        exits.append(
            (lease, original, error, before, lease._positive not in _POSITIVE_QUARANTINE)
        )
        return result

    return observe


async def test_genuine_qualification_audit_actor_substitution_rolls_back_actual_proof_writer(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(key, session, case.clock)
    token_hash, jti_hash = _request_hashes(request)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    real_append, real_exit = AsyncAuditLedger.append, _ClosedEnrollmentLease.__exit__
    appended, exits = [], []

    async def append(ledger, original, draft, **kwargs):
        if draft.action_code != _QUALIFICATION_ACTION:
            return await real_append(ledger, original, draft, **kwargs)
        substituted_actor = f"subject:{UUID(int=991001)}"
        assert substituted_actor != draft.actor_pseudonym
        substituted = AuditDraft.model_validate(
            {**draft.model_dump(mode="python"), "actor_pseudonym": substituted_actor},
            strict=True,
        )
        receipt = await real_append(ledger, original, substituted, **kwargs)
        stored = dict(
            await original.run_sync(
                lambda tx: _packed_row(
                    tx,
                    "SELECT * FROM audit_receipts "
                    "WHERE json_extract(canonical_body_json,'$.event_id')=?",
                    (str(draft.event_id),),
                )
            )
        )
        assert AuditDraft.model_validate_json(stored["canonical_body_json"], strict=True) == (
            substituted
        )
        assert stored["canonical_body_json"].encode("utf-8") == canonical_bytes(substituted)
        assert str(receipt.receipt_id) == stored["id"]
        assert receipt.public_hash_hex == stored["public_hash_hex"]
        # The changed event is real, correctly authenticated audit data; only its
        # required owner-link is wrong. No SQL trigger or reader is replaced.
        original.owner_lockout._factors.require_audit(stored, substituted)
        proof, replay = await original.run_sync(
            lambda tx: _proof_rows(tx, token_hash, jti_hash)
        )
        proof, replay = dict(proof), dict(replay)
        assert proof["proof_public_key_p256_jwk_json"] == _public_jwk(key)
        assert proof["current_nonce_sha256"] != hashlib.sha256(
            session.proof_nonce.encode("ascii")
        ).digest()
        assert replay["jti_sha256"] == jti_hash and replay["token_sha256"] == token_hash
        assert original.transaction_outcome.state == "active"
        assert not original.terminal_release_complete
        appended.append((original, draft, substituted, stored))
        return receipt

    with monkeypatch.context() as patch:
        patch.setattr(AsyncAuditLedger, "append", append)
        patch.setattr(
            _ClosedEnrollmentLease, "__exit__", _lease_exit_observer(real_exit, exits)
        )
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_audit_link_mismatch$") as caught:
            await _canonical_await(case.factory, service.verify_once(request))
    # Assert exactly one released original before any post-failure observer.
    (writer,) = _closed_allocations(custody, start, ("rolled_back",))
    assert len(appended) == len(exits) == 1
    assert appended[0][0] is writer
    lease, original, error, close_facts, released = exits[0]
    assert original is writer and lease._original is writer and error is caught.value
    assert close_facts == (True, True, "rolled_back", True) and released
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    # Includes the genuine appended audit, nonce CAS, replay INSERT and any
    # qualification/run effects: none may survive the original's rollback.
    assert after == before
    assert before["owner_lockout_qualifications"] == ()
    assert finished.state == "replacement_committed" and finished.revision == 4


async def test_lost_real_dpop_commit_reply_preserves_receipt_for_new_login_after_old_expiry(
    lockout_case, monkeypatch
):
    from tuntun_core.services.auth.owner_lockout_qualification import (
        OwnerLockoutQualificationService,
    )

    case = lockout_case
    finished, first_key, first_session, _, first_evidence = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(first_key, first_session, case.clock)
    token_hash, jti_hash = _request_hashes(request)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    real_qualify = OwnerLockoutQualificationService.qualify_in_uow
    real_commit, real_exit = UnitOfWork.commit, _ClosedEnrollmentLease.__exit__
    primary = RuntimeError("synthetic_dpop_commit_reply_lost")
    qualified, committed, exits = [], [], []

    async def qualify(qualifier, original, lease, **kwargs):
        result = await real_qualify(qualifier, original, lease, **kwargs)
        assert result is not None
        readback = await _qualification_in_uow(
            original, case, finished.run_id, token_hash, jti_hash
        )
        assert readback.receipt == result
        assert await original.owner_lockout.require_qualification_in_uow(readback.run) == result
        assert result.login_admin_session_id == first_evidence.admin_session_id
        assert result.login_proof_key_sha256 == hashlib.sha256(_public_jwk(first_key)).hexdigest()
        assert result.login_proof_jti_sha256 == jti_hash.hex()
        assert result.qualified_at == utc_storage(kwargs["verified_at"])
        assert readback.proof["current_nonce_sha256"] == kwargs["next_nonce_sha256"]
        assert readback.proof["current_nonce_sha256"] != hashlib.sha256(
            first_session.proof_nonce.encode("ascii")
        ).digest()
        assert lease._original is original and lease._positive in _POSITIVE_QUARANTINE
        assert original.transaction_outcome.state == "active"
        assert not original.terminal_release_complete
        qualified.append((original, lease, readback))
        return result

    def commit(tx):
        # The actual database commit happens first; only its reply is lost.
        real_commit(tx)
        if qualified and tx is qualified[0][0]._sync:
            committed.append((tx, tx.transaction_outcome.state))
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(OwnerLockoutQualificationService, "qualify_in_uow", qualify)
        patch.setattr(UnitOfWork, "commit", commit)
        patch.setattr(
            _ClosedEnrollmentLease, "__exit__", _lease_exit_observer(real_exit, exits)
        )
        start = len(custody["originals"])
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, service.verify_once(request))
    assert caught.value is primary
    # No readback, retry or post-failure observer may precede these assertions.
    (writer,) = _closed_allocations(custody, start, ("committed",))
    assert len(qualified) == len(committed) == len(exits) == 1
    original, lease, in_writer = qualified[0]
    assert original is writer and committed == [(writer._sync, "committed")]
    assert exits[0] == (lease, writer, primary, (True, True, "committed", True), True)

    # This explicit accepted observer authenticates the genuinely committed
    # receipt and SQL audit after the failed reply and positive terminal release.
    first = await _committed_qualification(case, finished.run_id, token_hash, jti_hash)
    assert first == in_writer
    after_commit = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_proof_changes(before, after_commit, first=True)

    # The lost reply cannot turn the consumed request into an authority bypass.
    # Exercise replay while the old session/iat are still fresh, before expiry.
    replay_start = len(custody["originals"])
    with pytest.raises(PermissionError, match="^loopback_dpop_rejected$"):
        await _canonical_await(case.factory, service.verify_once(request))
    _closed_allocations(custody, replay_start, ("rolled_back",))
    assert dict(await _canonical_await(case.factory, case.snapshot())) == after_commit

    case.clock.advance(
        first_session.absolute_expires_at - case.clock.now() + timedelta(seconds=1)
    )
    assert first_session.idle_expires_at < case.clock.now()
    assert first_session.absolute_expires_at < case.clock.now()
    second_key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(second_key) not in {_public_jwk(first_key), case.recovery_public_jwk}
    second_session, second_challenge, second_observation = await _login(
        case, monkeypatch, first.run, second_key, sign_count=2, service=service
    )
    _, _, callback_run, second_session_id, _, _ = second_observation
    assert callback_run == first.run
    assert str(second_session_id) != first.receipt.login_admin_session_id
    assert str(second_challenge.id) != first.receipt.login_challenge_id
    assert second_session.loopback_token != first_session.loopback_token
    assert case.clock.now() < min(
        second_session.idle_expires_at, second_session.absolute_expires_at
    )
    after_login = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in (
        "owner_lockout_runs", "owner_lockout_login_evidence",
        "owner_lockout_qualifications", "audit_receipts",
    ):
        assert after_login[table] == after_commit[table]
    second = await _prove(
        case, monkeypatch, finished, second_key, second_session, service, previous=first
    )
    assert second.receipt == first.receipt
    assert second.qualified_row == first.qualified_row and second.audit_row == first.audit_row
    assert second.receipt.login_admin_session_id != str(second_session_id)
    assert second.replay["jti_sha256"].hex() != first.receipt.login_proof_jti_sha256
    assert second.replay["seen_at"] > first.receipt.login_proof_verified_at
```

The audit substitution test changes only a valid draft supplied to the **real**
append function; its actual inserted SQL row and chain authentication are observed
before the production reader rejects the incorrect actor. It does not mutate an
immutable table or simulate a repository read.

The lost-reply test uses exactly one proof writer before its first explicit observer,
asserts positive lease release after committed terminal close, then reuses the
existing full positive `_prove` helper for the later session. The second session's
proof does not require the expired first session to remain live and appends no new
qualification audit. The replay denial is one additional operation inside the same
test, not an additional collected case or a retry performed by production.

Both cases retain all existing fixture custody and real close paths; they introduce
no new engines, detached tasks, low-level connection close, manual cleanup,
quarantine clearing, schema change or fabricated positive qualification evidence.
