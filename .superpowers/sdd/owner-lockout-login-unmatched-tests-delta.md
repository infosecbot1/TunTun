# Genuine unmatched ordinary login: configured/unconfigured control

2026-09-24. Source-only proposal; unimplemented/unexecuted by this reviewer.
One parameterized native test, two cases. No new fixture branch, database,
factory, cleanup owner, replacement, run, or evidence seeding.

## Necessary credential setup fact

The existing `reservation_inputs` branch exposes `case.old_id` and
`case.old_canonical.service`, but its old credential comes from
`test_webauthn_persistence._credential`: `public_key_cose=bytes(range(33,97))`
is placeholder material, not a signable P-256 credential. The accepted
`canonical_consumers` fixture path already uses `_cose_public(private89)` for
genuine old-credential assertions. Reuse that exact encoding/signing pattern
in this test only: through the accepted `_canonical_sql` fixture writer,
replace **only this old credential's test public key before the baseline**.
Retain its actual UUID, credential ID, user handle, scope, version and counter.
No broad fixture change or new exposed field is needed.

Do not call `_actual_replacement`: this is deliberately a genuine login before
any reservation/replacement exists. Its normal request has no recovery run/key.

## Complete proposed module

Target `tests/integration/storage/test_owner_lockout_login_unmatched.py`.
Reuse the applied `_normal_login_request` and negative-case real-verifier/lease
observers; neither helper substitutes a production result.

```python
from __future__ import annotations

import hashlib
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.api.auth_dtos import LoopbackOrLanSessionView
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_candidate import _closed_allocations
from tests.integration.storage.test_owner_lockout_login import _normal_login_request
from tests.integration.storage.test_owner_lockout_login_negatives import (
    _observe_assertion_and_lease,
)
from tests.owner_lockout_support import _canonical_await, _canonical_sql, _cose_public, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


@pytest.mark.parametrize("configured", [False, True], ids=["unconfigured", "configured"])
async def test_genuine_unmatched_old_credential_login_keeps_ordinary_behavior(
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
        return tuple(tx.exec_driver_sql(
            "SELECT credential_id_bytes,user_handle,public_key_cose,sign_count "
            "FROM webauthn_credentials WHERE id=?",
            (str(case.old_id),),
        ).one())

    credential_bytes, user_handle, stored_key, old_counter = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, genuine_fixture_key, commit=True),
    )
    assert type(credential_bytes) is bytes and type(user_handle) is bytes
    assert stored_key == public_cose and old_counter == 0
    service = case.make_owner_login() if configured else case.old_canonical.service
    service.require_uow_factory(case.factory)
    normal_key = ec.generate_private_key(ec.SECP256R1())
    request, challenge = await _normal_login_request(
        case.factory,
        case.clock,
        service,
        credential_bytes=credential_bytes,
        user_handle=user_handle,
        credential_private=credential_private,
        session_proof_private=normal_key,
        sign_count=2,
    )
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_runs"] == ()
    assert before["owner_lockout_retirement_snapshots"] == ()
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    custody = owner_custody_for(case.factory)
    found = []

    with monkeypatch.context() as patch:
        genuine, bound = _observe_assertion_and_lease(patch)
        if configured:
            from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder

            real_find = OwnerLockoutLoginRecorder.find_in_uow

            async def find(recorder, tx, lease, *, credential_id, now):
                result = await real_find(
                    recorder, tx, lease, credential_id=credential_id, now=now
                )
                assert credential_id == case.old_id and result is None
                found.append((tx, lease))
                return result

            async def no_record(*args, **kwargs):
                raise AssertionError("unmatched ordinary login must not call lockout recorder")

            patch.setattr(OwnerLockoutLoginRecorder, "find_in_uow", find)
            patch.setattr(OwnerLockoutLoginRecorder, "record_login_in_uow", no_record)
        start = len(custody["originals"])
        session = await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    originals = _closed_allocations(custody, start, ("committed", "rolled_back", "committed"))
    assert len(genuine) == 1 and genuine[0].credential_id == credential_bytes
    if configured:
        assert len(found) == len(bound) == 1
        assert found[0][0] is bound[0][1] is originals[2]
        assert found[0][1] is bound[0][0]
        assert bound[0][0]._original is originals[2]
    else:
        assert found == bound == []
    assert type(session) is LoopbackOrLanSessionView and session.access_mode == "loopback"
    assert session.loopback_token is not None and session.proof_nonce is not None
    assert session.csrf_token is None
    token_hash = hashlib.sha256(session.loopback_token.encode("ascii")).digest()

    def stored_login(tx):
        actual = tuple(tx.exec_driver_sql(
            "SELECT s.id,s.access_mode,s.session_version,s.authenticated_at,s.revoked_at,"
            "a.credential_id,a.credential_version,p.proof_public_key_p256_jwk_json,"
            "p.current_nonce_sha256,p.revoked_at,c.sign_count,c.last_used_at,c.revoked_at "
            "FROM loopback_session_proofs AS p "
            "JOIN admin_sessions AS s ON s.id=p.admin_session_id "
            "JOIN webauthn_session_authorities AS a ON a.admin_session_id=s.id "
            "JOIN webauthn_credentials AS c ON c.id=a.credential_id "
            "WHERE p.token_sha256=?",
            (token_hash,),
        ).one())
        consumed = tuple(tx.exec_driver_sql(
            "SELECT purpose,consumed_at FROM webauthn_challenges WHERE id=?",
            (str(challenge.id),),
        ).one())
        return actual, consumed

    actual, consumed = await _canonical_await(
        case.factory, _canonical_sql(case.factory, stored_login)
    )
    assert UUID(actual[0]).int != 0
    timestamp = utc_storage(case.clock.now())
    assert actual[1:] == (
        "loopback", 1, timestamp, None,
        str(case.old_id), 1, _public_jwk(normal_key),
        hashlib.sha256(session.proof_nonce.encode("ascii")).digest(),
        None, 2, timestamp, None,
    )
    assert consumed == ("login", timestamp)
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    ordinary_changes = {
        "webauthn_rate_limits", "webauthn_challenges", "webauthn_credentials",
        "admin_sessions", "webauthn_session_authorities", "loopback_session_proofs",
    }
    assert {name: rows for name, rows in after.items() if name not in ordinary_changes} == {
        name: rows for name, rows in before.items() if name not in ordinary_changes
    }
    for table in ("admin_sessions", "webauthn_session_authorities", "loopback_session_proofs"):
        assert len(after[table]) == len(before[table]) + 1
        assert set(before[table]).issubset(set(after[table]))
    assert after["owner_lockout_runs"] == ()
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
```

The configured case delegates the actual reverse lookup and proves its only
result is `None`; it asserts the evidence recorder is not invoked. The
unconfigured case uses the already composed ordinary service. Both perform
actual P-256 assertion verification and durable normal session/proof issuance.
The configured case is expected to inherit closed-lease custody for its final
original, but not a fabricated run, scope check or evidence requirement.

The setup changes only a disposable pre-reservation test credential's public
key; it is not a production credential update or public registration claim.
Do not call DPoP to verify this test: first-DPoP remains a separate component,
and the direct token-keyed SQL oracle already proves ordinary session issuance.

## Applied negative test source review

`tests/integration/storage/test_owner_lockout_login_negatives.py` retains the
proposed three concrete tests after formatting. No source defect found:
the baseline excludes option generation and deliberate corruption, only the
checked rate increment may persist, and the evidence-readback case delegates
the actual read and authenticates it before damaging its returned MAC. The
reported absent-guard RED (`c276ed`, DID NOT RAISE) is therefore meaningful
behavioral evidence, distinct from the missing-recorder-module RED (`d23757`).
This paragraph is source assessment, not an independently executed result.
