# Initial native DPoP qualification test delta

2026-09-24. Source-only proposal; no Python file was changed and no import, test,
lint, native, installed, Git, network or cleanup operation was run for this note.
ROOT owns application and finite runtime verification.

The three initial cases below use the actual reservation → candidate → factors →
finish → ordinary login → signed DPoP path. They do not seed a run, login evidence,
qualification or audit row and do not substitute verifier results. They reuse the
existing custody, fixture, signer and ordinary-login helpers.

ROOT confirmed the qualification constructor/callback below and that `verify_once`
owns exactly one final writer, with no rate-admission or preflight writer. Audit
contracts were coordinated with `dpop_audit`: terminal `load_in_uow` authenticates
the actual linked SQL audit receipt. The first missing qualifier import remains
lazy, after each first genuine ordinary login; it must not fail collection or
fixture setup. These are initial positive cases, not the complete failure matrix.

## Minimal fixture addition

In the `reservation_inputs` branch of `tests/owner_lockout_support.py`, replace
only the existing `make_owner_login` function with this function. No new engine,
factory, key material, custody registry, seeding or cleanup is introduced. The
default path does not pass the new keyword before production supports it.

```python
            def make_owner_login(qualify=False):
                from tuntun_core.services.auth.owner_lockout_login import (
                    OwnerLockoutLoginRecorder,
                )

                qualification = {}
                if qualify:
                    from tuntun_core.services.auth.owner_lockout_qualification import (
                        OwnerLockoutQualificationService,
                    )

                    qualification["owner_lockout_qualification"] = (
                        OwnerLockoutQualificationService(
                            factory,
                            scope_authority,
                            AsyncAuditLedger(audit_chain),
                            PrivateCommitmentService(keys.audit_payload),
                        )
                    )
                return ProductionOwnerPasskeyAuthService(
                    uow_factory=factory,
                    clock=clock,
                    relying_party=relying_party,
                    local_authentication=services.authentication,
                    binding_root=keys.action_parameters.root_key,
                    binding_key_id=keys.action_parameters.key_id,
                    owner_lockout_login=OwnerLockoutLoginRecorder(
                        factory, clock, scope_authority, authenticator
                    ),
                    **qualification,
                )
```

## Complete proposed test module

Apply as `tests/integration/storage/test_owner_lockout_dpop.py`. Existing helpers
already verify genuine WebAuthn signature/counter results and release all original
transactions. The proof helper wraps the genuine DPoP verifier and audit producer,
then calls their originals unchanged. Its readbacks do not allocate another writer
inside the qualifier. The lease observer records closure facts and calls the real
exit before asserting them, so it cannot itself strand a lock on assertion failure.

```python
from __future__ import annotations

import base64
import hashlib
import json
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.dpop import LoopbackDpopVerifier
from tuntun_core.services.auth.owner_lockout_records import parse_qualification_columns
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.integration.storage.test_owner_lockout_login import (
    _ORDINARY_LOGIN_TABLES,
    _normal_login,
    _read_login_evidence,
    _released_since,
)
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_old_dpop,
    _public_jwk,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_QUALIFICATION_ACTION = "auth.owner_lockout.replacement_login_verified"
_PROOF_TABLES = {"loopback_session_proofs", "loopback_dpop_replays"}
_QUALIFICATION_TABLES = {"owner_lockout_runs", "owner_lockout_qualifications", "audit_receipts"}


def _packed_row(tx, statement, parameters):
    return tuple(sorted(dict(tx.exec_driver_sql(statement, parameters).mappings().one()).items()))


def _proof_rows(tx, token_hash, jti_hash):
    proof = _packed_row(
        tx,
        "SELECT p.token_sha256,p.admin_session_id,p.proof_public_key_p256_jwk_json,"
        "p.current_nonce_sha256,p.issued_at,p.nonce_issued_at,p.revoked_at AS proof_revoked_at,"
        "s.household_id,s.subject_id,s.owner_generation,s.profile_version,s.session_version,"
        "s.access_mode,s.authenticated_at,s.idle_expires_at,s.absolute_expires_at,"
        "s.revoked_at AS session_revoked_at,a.credential_id,a.credential_version,"
        "c.sign_count AS credential_sign_count,c.last_used_at AS credential_last_used_at,"
        "c.revoked_at AS credential_revoked_at "
        "FROM loopback_session_proofs AS p "
        "JOIN admin_sessions AS s ON s.id=p.admin_session_id "
        "JOIN webauthn_session_authorities AS a ON a.admin_session_id=s.id "
        "JOIN webauthn_credentials AS c ON c.id=a.credential_id "
        "WHERE p.token_sha256=?",
        (token_hash,),
    )
    replay = _packed_row(
        tx,
        "SELECT jti_sha256,token_sha256,seen_at,expires_at "
        "FROM loopback_dpop_replays WHERE jti_sha256=? AND token_sha256=?",
        (jti_hash, token_hash),
    )
    return proof, replay


async def _qualification_in_uow(original, case, run_id, token_hash, jti_hash):
    # This production reader authenticates run, retirement, login evidence,
    # qualification and the actual referenced audit row, including chain HMAC.
    run = await original.owner_lockout.load_in_uow(run_id)
    assert run.state == "replacement_login_verified" and run.revision == 5
    qualified_row = dict(
        await original.run_sync(
            lambda tx: _packed_row(
                tx, "SELECT * FROM owner_lockout_qualifications WHERE run_id=?", (str(run_id),)
            )
        )
    )
    login_row = dict(
        await original.run_sync(
            lambda tx: _packed_row(
                tx,
                "SELECT * FROM owner_lockout_login_evidence WHERE admin_session_id=?",
                (qualified_row["login_admin_session_id"],),
            )
        )
    )
    receipt = parse_qualification_columns(qualified_row, login_row, run, case.authenticator)
    audit_row = dict(
        await original.run_sync(
            lambda tx: _packed_row(
                tx,
                "SELECT * FROM audit_receipts "
                "WHERE json_extract(canonical_body_json,'$.event_id')=?",
                (receipt.login_audit_event_id,),
            )
        )
    )
    audit = AuditDraft.model_validate_json(audit_row["canonical_body_json"], strict=True)
    assert canonical_bytes(audit) == audit_row["canonical_body_json"].encode("utf-8")
    assert str(audit.event_id) == receipt.login_audit_event_id
    assert audit.action_code == _QUALIFICATION_ACTION
    assert audit.actor_pseudonym == f"subject:{run.scope.owner_subject_id}"
    assert audit.outcome == "allow" and audit.reason_code == "owner_lockout_recovery"
    assert audit.correlation_id == run_id
    assert utc_storage(audit.occurred_at) == receipt.qualified_at == run.updated_at
    challenge = dict(
        await original.run_sync(
            lambda tx: _packed_row(
                tx,
                "SELECT id,purpose,issued_at,expires_at,consumed_at "
                "FROM webauthn_challenges WHERE id=?",
                (receipt.login_challenge_id,),
            )
        )
    )
    assert challenge["purpose"] == "login"
    assert challenge["consumed_at"] == login_row["authenticated_at"]
    assert challenge["issued_at"] <= challenge["consumed_at"] < challenge["expires_at"]
    proof, replay = await original.run_sync(lambda tx: _proof_rows(tx, token_hash, jti_hash))
    return SimpleNamespace(
        run=run,
        receipt=receipt,
        qualified_row=qualified_row,
        login_row=login_row,
        audit_row=audit_row,
        audit=audit,
        challenge=challenge,
        proof=dict(proof),
        replay=dict(replay),
    )


async def _committed_qualification(case, run_id, token_hash, jti_hash):
    async def read():
        async with owner_original(case.factory) as original:
            result = await _qualification_in_uow(original, case, run_id, token_hash, jti_hash)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return result

    return await _canonical_await(case.factory, read())


async def _login(case, monkeypatch, run, key, *, sign_count, service):
    assert run.candidate is not None
    return await _normal_login(
        case.factory,
        case.clock,
        service,
        monkeypatch,
        credential_bytes=base64.b64decode(run.candidate.credential_id_bytes_b64),
        user_handle=base64.b64decode(run.candidate.user_handle_b64),
        credential_private=ec.derive_private_key(79, ec.SECP256R1()),
        session_proof_private=key,
        sign_count=sign_count,
    )


async def _prepared_login(case, monkeypatch):
    finished, _ = await _actual_replacement(case, monkeypatch)
    key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(key) != case.recovery_public_jwk
    session, challenge, observation = await _login(
        case, monkeypatch, finished, key, sign_count=1, service=case.make_owner_login()
    )
    evidence = await _read_login_evidence(
        case, finished, session, challenge, observation, key, 1
    )
    return finished, key, session, challenge, evidence


def _only_proof_changes(before, after, *, first):
    assert after.keys() == before.keys()
    allowed = _PROOF_TABLES | (_QUALIFICATION_TABLES if first else set())
    for table in before:
        if table not in allowed:
            assert after[table] == before[table]
    assert len(after["loopback_session_proofs"]) == len(before["loopback_session_proofs"])
    assert len(set(after["loopback_session_proofs"]) - set(before["loopback_session_proofs"])) == 1
    assert len(set(before["loopback_session_proofs"]) - set(after["loopback_session_proofs"])) == 1
    assert len(after["loopback_dpop_replays"]) == len(before["loopback_dpop_replays"]) + 1
    assert set(before["loopback_dpop_replays"]).issubset(set(after["loopback_dpop_replays"]))
    if first:
        assert before["owner_lockout_qualifications"] == ()
        assert len(after["owner_lockout_qualifications"]) == 1
        assert len(after["owner_lockout_runs"]) == len(before["owner_lockout_runs"]) == 1
        assert after["owner_lockout_runs"] != before["owner_lockout_runs"]
        assert len(after["audit_receipts"]) == len(before["audit_receipts"]) + 1
        assert set(before["audit_receipts"]).issubset(set(after["audit_receipts"]))


async def _prove(case, monkeypatch, finished, key, session, service, *, previous=None):
    from tuntun_core.services.auth.owner_lockout_qualification import (
        OwnerLockoutQualificationService,
    )

    before = dict(await _canonical_await(case.factory, case.snapshot()))
    # The existing signer produces canonical payload bytes and a real ECDSA
    # signature with the current session key; its request contains no run ID.
    request = _canonical_old_dpop(key, session, case.clock)
    encoded = request.proof.split(".")[1]
    payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
    jti_hash = hashlib.sha256(payload["jti"].encode("utf-8")).digest()
    old_nonce_hash = hashlib.sha256(session.proof_nonce.encode("ascii")).digest()
    assert payload["iat"] == int(case.clock.now().timestamp())
    real_verify = LoopbackDpopVerifier.verify
    real_qualify = OwnerLockoutQualificationService.qualify_in_uow
    real_append = AsyncAuditLedger.append
    real_exit = _ClosedEnrollmentLease.__exit__
    genuine, audits, qualified, exits = [], [], [], []

    def verify(verifier, proof_request, **kwargs):
        result = real_verify(verifier, proof_request, **kwargs)
        assert proof_request is request
        assert verifier.public_key_jwk_json == _public_jwk(key)
        assert kwargs["expected_nonce_sha256"] == old_nonce_hash
        assert result.token_sha256 == token_hash and result.jti_sha256 == jti_hash
        assert result.iat == payload["iat"]
        genuine.append((result, kwargs["now"]))
        return result

    async def append(ledger, tx, draft, **kwargs):
        result = await real_append(ledger, tx, draft, **kwargs)
        if draft.action_code == _QUALIFICATION_ACTION:
            audits.append((tx, draft, result))
        return result

    async def qualify(qualifier, tx, lease, **kwargs):
        assert len(genuine) == 1
        verification, verified_at = genuine[0]
        assert kwargs["verification"] is verification
        assert kwargs["verified_at"] == verified_at
        assert kwargs["proof_public_key_p256_jwk_json"] == _public_jwk(key)
        assert lease._original is tx and lease._positive in _POSITIVE_QUARANTINE
        assert not tx.terminal_release_complete
        assert tx.transaction_outcome.state == "active"
        assert not tx.transaction_outcome.exit_complete
        entering = await tx.owner_lockout.load_in_uow(finished.run_id)
        assert entering == (finished if previous is None else previous.run)
        # The real nonce CAS/replay INSERT has happened before qualification.
        proof, replay = await tx.run_sync(lambda sql: _proof_rows(sql, token_hash, jti_hash))
        proof, replay = dict(proof), dict(replay)
        assert proof["admin_session_id"] == str(kwargs["principal"].admin_session_id)
        assert proof["current_nonce_sha256"] == kwargs["next_nonce_sha256"] != old_nonce_hash
        assert proof["nonce_issued_at"] == utc_storage(verified_at)
        assert replay == {
            "jti_sha256": jti_hash,
            "token_sha256": token_hash,
            "seen_at": utc_storage(verified_at),
            "expires_at": proof["absolute_expires_at"],
        }
        result = await real_qualify(qualifier, tx, lease, **kwargs)
        assert result is not None
        assert tx.transaction_outcome.state == "active"
        readback = await _qualification_in_uow(tx, case, finished.run_id, token_hash, jti_hash)
        assert readback.receipt == result
        assert readback.proof == proof and readback.replay == replay
        assert readback.proof["proof_public_key_p256_jwk_json"] == _public_jwk(key)
        assert readback.proof["credential_id"] == result.replacement_credential_id
        assert readback.proof["credential_version"] == 1
        assert readback.proof["credential_sign_count"] == (1 if previous is None else 2)
        assert readback.proof["credential_last_used_at"] == readback.proof["authenticated_at"]
        assert readback.proof["credential_revoked_at"] is None
        assert readback.proof["proof_revoked_at"] is readback.proof["session_revoked_at"] is None
        assert readback.proof["household_id"] == finished.scope.household_id
        assert readback.proof["subject_id"] == finished.scope.owner_subject_id
        assert readback.proof["owner_generation"] == finished.scope.owner_generation
        assert readback.proof["profile_version"] == finished.scope.profile_version
        assert readback.proof["session_version"] == 1 and readback.proof["access_mode"] == "loopback"
        assert utc_storage(kwargs["now"]) < min(
            readback.proof["idle_expires_at"], readback.proof["absolute_expires_at"]
        )
        if previous is None:
            assert readback.run == finished.model_copy(
                update={"state": "replacement_login_verified", "revision": 5,
                        "updated_at": utc_storage(verified_at)}
            )
            assert result.login_admin_session_id == str(kwargs["principal"].admin_session_id)
            assert result.login_proof_key_sha256 == hashlib.sha256(_public_jwk(key)).hexdigest()
            assert result.login_proof_jti_sha256 == jti_hash.hex()
            assert result.login_proof_verified_at == result.qualified_at == utc_storage(verified_at)
            assert len(audits) == 1 and audits[0][0] is tx
            _, draft, audit_receipt = audits[0]
            assert readback.audit == draft
            assert str(audit_receipt.receipt_id) == readback.audit_row["id"]
            assert audit_receipt.public_hash_hex == readback.audit_row["public_hash_hex"]
        else:
            assert result == previous.receipt
            assert readback.run == previous.run
            assert readback.qualified_row == previous.qualified_row
            assert readback.login_row == previous.login_row
            assert readback.audit_row == previous.audit_row
            assert audits == []
        assert result.recovery_proof_key_sha256 == finished.reservation.browser_proof_key_sha256
        assert result.recovery_proof_key_sha256 != result.login_proof_key_sha256
        qualified.append((tx, lease, kwargs, readback))
        return result

    def lease_exit(lease, kind, error, traceback):
        original = lease._original
        outcome = original.transaction_outcome if original is not None else None
        before_exit = (
            lease._positive in _POSITIVE_QUARANTINE,
            original is not None and original.terminal_release_complete,
            outcome is not None and outcome.state == "committed",
            outcome is not None and outcome.exit_complete,
        )
        result = real_exit(lease, kind, error, traceback)
        exits.append((lease, original, before_exit, lease._positive not in _POSITIVE_QUARANTINE))
        return result

    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    with monkeypatch.context() as patch:
        patch.setattr(LoopbackDpopVerifier, "verify", verify)
        patch.setattr(OwnerLockoutQualificationService, "qualify_in_uow", qualify)
        patch.setattr(AsyncAuditLedger, "append", append)
        patch.setattr(_ClosedEnrollmentLease, "__exit__", lease_exit)
        result = await _canonical_await(case.factory, service.verify_once(request))
    originals = _released_since(custody, start)
    assert len(genuine) == len(qualified) == len(exits) == len(originals) == 1
    writer, lease, callback, in_writer = qualified[0]
    assert originals[0] is writer
    assert exits[0] == (lease, writer, (True, True, True, True), True)
    assert writer.transaction_outcome.state == "committed"
    assert result.principal == callback["principal"]
    assert result.principal.admin_session_id == UUID(in_writer.proof["admin_session_id"])
    assert result.next_nonce != session.proof_nonce
    assert hashlib.sha256(result.next_nonce.encode("ascii")).digest() == callback["next_nonce_sha256"]
    committed = await _committed_qualification(case, finished.run_id, token_hash, jti_hash)
    assert committed == in_writer
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_proof_changes(before, after, first=previous is None)
    return committed


async def test_first_actual_session_dpop_qualifies_in_its_nonce_replay_writer(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, challenge, evidence = await _prepared_login(case, monkeypatch)
    # First RED occurs here, in the body after genuine replacement and login,
    # while the lazily imported qualification service is still unimplemented.
    service = case.make_owner_login(qualify=True)
    qualified = await _prove(case, monkeypatch, finished, key, session, service)
    assert qualified.receipt.login_admin_session_id == evidence.admin_session_id
    assert qualified.receipt.login_challenge_id == str(challenge.id) == evidence.login_challenge_id
    assert qualified.receipt.login_proof_key_sha256 == evidence.session_proof_key_sha256
    assert qualified.receipt.qualified_at >= evidence.authenticated_at


async def test_first_dpop_after_consumed_login_challenge_expiry_qualifies_live_session(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, challenge, evidence = await _prepared_login(case, monkeypatch)
    case.clock.advance(challenge.expires_at - case.clock.now() + timedelta(seconds=1))
    assert challenge.expires_at < case.clock.now() < min(
        session.idle_expires_at, session.absolute_expires_at
    )
    assert _public_jwk(key) != case.recovery_public_jwk
    service = case.make_owner_login(qualify=True)
    # _prove creates the request only now, with a fresh signed iat. It neither
    # reuses the recovery key nor extends the consumed login challenge deadline.
    qualified = await _prove(case, monkeypatch, finished, key, session, service)
    assert qualified.receipt.login_admin_session_id == evidence.admin_session_id
    assert qualified.receipt.login_challenge_id == str(challenge.id)
    assert qualified.receipt.qualified_at > utc_storage(challenge.expires_at)
    assert qualified.challenge["expires_at"] == utc_storage(challenge.expires_at)
    assert qualified.challenge["consumed_at"] == evidence.authenticated_at


async def test_fresh_normal_login_after_qualification_observes_immutable_first_receipt(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, first_key, first_session, _, first_evidence = await _prepared_login(case, monkeypatch)
    first = await _prove(
        case, monkeypatch, finished, first_key, first_session, case.make_owner_login(qualify=True)
    )
    before_login = dict(await _canonical_await(case.factory, case.snapshot()))
    case.clock.advance(1)
    second_key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(second_key) not in {_public_jwk(first_key), case.recovery_public_jwk}
    service = case.make_owner_login(qualify=True)
    second_session, second_challenge, second_observation = await _login(
        case, monkeypatch, first.run, second_key, sign_count=2, service=service
    )
    _, _, callback_run, second_session_id, _, _ = second_observation
    assert callback_run == first.run
    assert str(second_session_id) != first_evidence.admin_session_id
    assert str(second_challenge.id) != first_evidence.login_challenge_id
    assert second_session.loopback_token != first_session.loopback_token
    after_login = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in before_login:
        if table not in _ORDINARY_LOGIN_TABLES:
            assert after_login[table] == before_login[table]
    # The existing recorder returns None for a terminal run: no new pending
    # evidence is needed, and the original immutable evidence stays retained.
    assert after_login["owner_lockout_login_evidence"] == before_login["owner_lockout_login_evidence"]
    for table in ("admin_sessions", "webauthn_session_authorities", "loopback_session_proofs"):
        assert len(after_login[table]) == len(before_login[table]) + 1
        assert set(before_login[table]).issubset(set(after_login[table]))
    second = await _prove(
        case, monkeypatch, finished, second_key, second_session, service, previous=first
    )
    assert second.receipt == first.receipt
    assert second.receipt.login_admin_session_id != str(second_session_id)
    assert second.receipt.login_proof_key_sha256 != hashlib.sha256(_public_jwk(second_key)).hexdigest()
    assert second.replay["jti_sha256"].hex() != second.receipt.login_proof_jti_sha256
    assert second.replay["seen_at"] > second.receipt.login_proof_verified_at
```

## ROOT verification expectations

Before production implementation, the default fixture composition and existing
producer path must complete before the missing lazy qualifier import causes RED.
ROOT should report an earlier producer failure as such, not as the requested RED.
After implementation, the exact three native cases must reach the real proof
verifier, callback, genuine audit producer on first qualification, authenticated
SQL readback and positive lease exit assertions. No full-suite, installed operation
or family-writer implementation is implied by this proposal.
