# Three finite observation and unmatched-proof cases

2026-09-24. Source-only proposal; no Python edit, import, runtime, Git, network,
installed/native operation or cleanup was performed. ROOT applies and verifies.

Source-confirmed against the applied proof/negative helpers and
`test_owner_lockout_login_unmatched.py`. The first case retains actual proof time
T, advances the real clock to T+2 before the coordinator captures `observed`, then
exposes T+1 only after real qualification and authenticated SQL readback. Its
denial must therefore be the retained-observation regression check, while proof
freshness and session validity remain satisfied. The second uses the same genuine
old credential setup and signed login as the existing unmatched-login test, then
exercises actual DPoP twice through parametrization: qualifier disabled and enabled.
The disabled path executes the real no-match SQL guard; the enabled path executes
the real repository lookup returning no matching run. No case forges positive
evidence or substitutes verifier or repository results.

## Append one case to test_owner_lockout_dpop_negatives.py

Existing imports and helpers suffice; no changes to them are required.

```python
async def test_final_proof_time_cannot_regress_behind_retained_intermediate_observation(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(key, session, case.clock)
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)
    real_now = case.clock.now
    started, offset = real_now(), timedelta()
    real_transition = service._verify_loopback_in_uow
    transitions = []

    async def transition(original, proof_request, now, **kwargs):
        result = await real_transition(original, proof_request, now, **kwargs)
        assert proof_request is request and now == started == real_now()
        assert original.transaction_outcome.state == "active"
        transitions.append((original, result))
        case.clock.advance(2)
        return result

    async def regress_after_qualification(original, lease, kwargs, readback):
        nonlocal offset
        assert kwargs["verified_at"] == started
        assert kwargs["now"] == started + timedelta(seconds=2) == real_now()
        assert readback.receipt.login_proof_verified_at == utc_storage(started)
        offset = -timedelta(seconds=1)
        final = case.clock.now()
        assert kwargs["verified_at"] < final < kwargs["now"]
        assert final == started + timedelta(seconds=1)
        assert abs(int(final.timestamp()) - kwargs["verification"].iat) == 1
        assert kwargs["principal"].authenticated_at <= final
        assert final < min(session.idle_expires_at, session.absolute_expires_at)

    with monkeypatch.context() as patch:
        observed = _observe_proof_failure(
            patch, case, finished, key, session, request,
            after_qualify=regress_after_qualification,
        )
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(service, "_verify_loopback_in_uow", transition)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_qualification_clock_regressed$"):
            await _canonical_await(case.factory, service.verify_once(request))
    original = _require_rollback_custody(case, start, observed, leased=True)
    assert len(transitions) == 1 and transitions[0][0] is original
    assert len(observed.genuine) == len(observed.rotations) == len(observed.audits) == 1
    assert len(observed.completed) == 1
    assert await _canonical_await(case.factory, case.snapshot()) == before
```

## New test_owner_lockout_dpop_unmatched.py

Only the old fixture credential's public key is installed through the established
owned SQL helper, exactly as in `login_unmatched`. The ordinary signed assertion
produces the session, authority, counter and key; the proof produces nonce/replay.
All other tables, including existing audit rows, remain byte-for-byte unchanged
across each proof. Both branches observe the real transition's actual writer;
the enabled callback additionally observes actual repository no-match and the
real qualifier's `None`, without supplying either value itself.

```python
from __future__ import annotations

import hashlib

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.api.auth_dtos import LoopbackOrLanSessionView
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth import owner_passkeys as owner_passkeys_module
from tuntun_core.services.auth.dpop import LoopbackDpopVerifier
from tuntun_core.services.auth.owner_lockout_qualification import OwnerLockoutQualificationService
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, require_owner_observation
from tests.integration.storage.test_owner_lockout_candidate import _closed_allocations
from tests.integration.storage.test_owner_lockout_dpop import _only_proof_changes, _proof_rows
from tests.integration.storage.test_owner_lockout_login import _normal_login_request, _released_since
from tests.integration.storage.test_owner_lockout_login_negatives import _observe_assertion_and_lease
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_old_dpop,
    _canonical_sql,
    _cose_public,
    _public_jwk,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


@pytest.mark.parametrize("configured", [False, True], ids=["disabled", "enabled"])
async def test_genuine_unmatched_ordinary_proof_keeps_behavior_with_optional_qualifier(
    lockout_case, monkeypatch, configured
):
    case = lockout_case
    credential_private = ec.derive_private_key(89, ec.SECP256R1())
    public_cose = _cose_public(credential_private)

    def genuine_fixture_key(tx):
        changed = tx.exec_driver_sql(
            "UPDATE webauthn_credentials SET public_key_cose=? WHERE id=?",
            (public_cose, str(case.old_id)),
        ).rowcount
        assert changed == 1
        return tuple(
            tx.exec_driver_sql(
                "SELECT credential_id_bytes,user_handle,public_key_cose,sign_count "
                "FROM webauthn_credentials WHERE id=?", (str(case.old_id),)
            ).one()
        )

    credential_bytes, user_handle, stored_key, old_count = await _canonical_await(
        case.factory, _canonical_sql(case.factory, genuine_fixture_key, commit=True)
    )
    assert stored_key == public_cose and old_count == 0
    service = case.make_owner_login(qualify=configured)
    key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(key) != case.recovery_public_jwk
    login_request, challenge = await _normal_login_request(
        case.factory, case.clock, service,
        credential_bytes=credential_bytes,
        user_handle=user_handle,
        credential_private=credential_private,
        session_proof_private=key,
        sign_count=2,
    )
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        assertions, login_leases = _observe_assertion_and_lease(patch)
        start = len(custody["originals"])
        session = await _canonical_await(
            case.factory, service.verify_passkey_assertion(login_request)
        )
    login_originals = _closed_allocations(
        custody, start, ("committed", "rolled_back", "committed")
    )
    assert len(assertions) == len(login_leases) == 1
    assert assertions[0].credential_id == credential_bytes
    assert login_leases[0][1] is login_originals[2]
    assert login_leases[0][0]._original is login_originals[2]
    assert type(session) is LoopbackOrLanSessionView and session.access_mode == "loopback"
    assert session.loopback_token is not None and session.proof_nonce is not None
    consumed = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tuple(tx.exec_driver_sql(
                "SELECT purpose,consumed_at FROM webauthn_challenges WHERE id=?",
                (str(challenge.id),),
            ).one()),
        ),
    )
    assert consumed == ("login", utc_storage(case.clock.now()))
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_runs"] == before["owner_lockout_retirement_snapshots"] == ()
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    request = _canonical_old_dpop(key, session, case.clock)
    token_hash = hashlib.sha256(session.loopback_token.encode("ascii")).digest()
    real_verify = LoopbackDpopVerifier.verify
    real_find = SqlOwnerLockoutRepository.find_session_run_in_uow
    real_qualify = OwnerLockoutQualificationService.qualify_in_uow
    real_exit = _ClosedEnrollmentLease.__exit__
    real_guard = owner_passkeys_module._require_no_unqualified_lockout_proof
    real_transition = service._verify_loopback_in_uow
    genuine, unmatched, callbacks, exits, guards, transitions = [], [], [], [], [], []

    def verify(verifier, proof_request, **kwargs):
        result = real_verify(verifier, proof_request, **kwargs)
        assert proof_request is request and verifier.public_key_jwk_json == _public_jwk(key)
        assert result.token_sha256 == token_hash
        assert kwargs["expected_nonce_sha256"] == hashlib.sha256(
            session.proof_nonce.encode("ascii")
        ).digest()
        genuine.append((result, kwargs["now"]))
        return result

    async def find(repository, admin_session_id):
        result = await real_find(repository, admin_session_id)
        assert result is None
        unmatched.append((repository._uow, admin_session_id))
        return result

    def guard(tx, admin_session_id):
        result = real_guard(tx, admin_session_id)
        guards.append((tx, admin_session_id))
        return result

    async def transition(original, proof_request, now, *, require_unmatched):
        result = await real_transition(
            original, proof_request, now, require_unmatched=require_unmatched
        )
        assert proof_request is request and require_unmatched is (not configured)
        assert len(genuine) == 1 and result.verification is genuine[0][0]
        assert now == genuine[0][1]
        rows = await original.run_sync(
            lambda tx: _proof_rows(tx, token_hash, result.verification.jti_sha256)
        )
        proof, replay = (dict(row) for row in rows)
        assert proof["admin_session_id"] == str(result.principal.admin_session_id)
        assert proof["credential_id"] == str(case.old_id) and proof["credential_version"] == 1
        assert proof["credential_sign_count"] == 2
        assert proof["credential_last_used_at"] == proof["authenticated_at"]
        assert proof["proof_public_key_p256_jwk_json"] == _public_jwk(key)
        assert proof["current_nonce_sha256"] == hashlib.sha256(
            result.next_nonce.encode("ascii")
        ).digest()
        assert proof["nonce_issued_at"] == utc_storage(now)
        assert replay == {
            "jti_sha256": result.verification.jti_sha256,
            "token_sha256": token_hash,
            "seen_at": utc_storage(now),
            "expires_at": proof["absolute_expires_at"],
        }
        assert original.transaction_outcome.state == "active"
        transitions.append((original, result, rows, original._sync))
        return result

    async def qualify(qualifier, original, lease, **kwargs):
        assert len(genuine) == 1 and kwargs["verification"] is genuine[0][0]
        assert lease._original is original and lease._positive in _POSITIVE_QUARANTINE
        assert original.transaction_outcome.state == "active"
        result = await real_qualify(qualifier, original, lease, **kwargs)
        assert result is None
        assert unmatched == [(original, kwargs["principal"].admin_session_id)]
        assert len(transitions) == 1 and transitions[0][0] is original
        rows = await original.run_sync(
            lambda tx: _proof_rows(tx, token_hash, kwargs["verification"].jti_sha256)
        )
        assert rows == transitions[0][2]
        assert original.transaction_outcome.state == "active"
        callbacks.append((original, lease, kwargs))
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

    with monkeypatch.context() as patch:
        patch.setattr(LoopbackDpopVerifier, "verify", verify)
        patch.setattr(SqlOwnerLockoutRepository, "find_session_run_in_uow", find)
        patch.setattr(OwnerLockoutQualificationService, "qualify_in_uow", qualify)
        patch.setattr(_ClosedEnrollmentLease, "__exit__", lease_exit)
        patch.setattr(owner_passkeys_module, "_require_no_unqualified_lockout_proof", guard)
        patch.setattr(service, "_verify_loopback_in_uow", transition)
        start = len(custody["originals"])
        result = await _canonical_await(case.factory, service.verify_once(request))
    originals = _released_since(custody, start)
    assert len(genuine) == len(transitions) == len(originals) == 1
    original, actual_transition, in_writer, native = transitions[0]
    assert original is originals[0] and original.transaction_outcome.state == "committed"
    if configured:
        assert len(unmatched) == len(callbacks) == len(exits) == 1 and guards == []
        callback_original, lease, callback = callbacks[0]
        assert callback_original is original and result.principal == callback["principal"]
        assert exits == [(lease, original, (True, True, True, True), True)]
    else:
        assert unmatched == callbacks == exits == []
        assert guards == [(native, result.principal.admin_session_id)]
    assert result.principal == actual_transition.principal
    assert result.next_nonce == actual_transition.next_nonce
    assert result.next_nonce != session.proof_nonce
    require_owner_observation(custody)
    committed = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: _proof_rows(tx, token_hash, genuine[0][0].jti_sha256),
        ),
    )
    assert committed == in_writer
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_proof_changes(before, after, first=False)
```

ROOT may format these source additions normally. Run exactly these three new cases
after source review; no broader runtime or family-writer change is implied.
