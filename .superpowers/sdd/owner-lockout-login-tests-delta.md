# Actual replacement login: two initial native tests

2026-09-24. Source-only complete test proposal. No Python edits/imports/runtime,
Git, network, installed database, native authentication or cleanup operations were
performed. This covers login evidence only, not DPoP qualification.

## Minimal shared helper extraction

Apply this narrowly to
`tests/integration/storage/test_owner_lockout_candidate_connected.py`. Retain every
line/assertion between the two shown anchors unchanged; do not seed a replacement
or weaken the original connected test. This is an exact source delta, not a new
fixture implementation.

```diff
-async def test_actual_reserve_candidate_factors_and_finish_are_connected(lockout_case, monkeypatch):
-    case = lockout_case
+async def _actual_replacement(case, monkeypatch):
     custody = owner_custody_for(case.factory)
@@
     assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
+    return finished, result
+
+
+async def test_actual_reserve_candidate_factors_and_finish_are_connected(lockout_case, monkeypatch):
+    await _actual_replacement(lockout_case, monkeypatch)
```

## Minimal lazy fixture composition

In the existing `reservation_inputs` branch of `tests/owner_lockout_support.py`,
after constructing `relying_party` and `recovery_key`, define this closure and add
`make_owner_login=make_owner_login` to its existing yielded `SimpleNamespace`.
No new database, factory, installation, credential, evidence or cleanup owner is
created. The delayed import intentionally keeps an absent implementation failure
inside the test body after the genuine connected setup.

```python
            def make_owner_login():
                from tuntun_core.services.auth.owner_lockout_login import (
                    OwnerLockoutLoginRecorder,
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
                )
```

## Complete proposed module

Target: `tests/integration/storage/test_owner_lockout_login.py`.

The normal-login helper accepts only ordinary credential material and a new normal
session proof key. It has no recovery run ID, recovery signing key, finish proof,
recovery factor or previous session input. A separate read-only oracle uses the
known run to authenticate the resulting database evidence.

```python
from __future__ import annotations

import base64
import hashlib
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.base import canonical_bytes
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionApi,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    parse_record,
)
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.integration.storage.test_production_owner_passkeys import (
    _assertion,
    _proof_public_key_b64,
)
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_options_challenge,
    _public_jwk,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_LOGIN_COLUMNS = (
    "admin_session_id",
    "run_id",
    "login_challenge_id",
    "session_proof_key_sha256",
    "authenticated_at",
    "evidence_json",
    "integrity_key_id",
    "integrity_hmac",
)
_ORDINARY_LOGIN_TABLES = {
    "webauthn_rate_limits",
    "webauthn_challenges",
    "webauthn_credentials",
    "admin_sessions",
    "webauthn_session_authorities",
    "loopback_session_proofs",
    "owner_lockout_login_evidence",
}


def _released_since(custody, start):
    originals = [original for original, _ in custody["originals"][start:]]
    assert originals
    for original in originals:
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.state in {"committed", "rolled_back"}
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
    return originals


async def _normal_login_request(
    factory,
    clock,
    service,
    *,
    credential_bytes,
    user_handle,
    credential_private,
    session_proof_private,
    sign_count,
):
    custody = owner_custody_for(factory)
    start = len(custody["originals"])
    options = await _canonical_await(factory, service.create_passkey_options(PasskeyOptionsRequest()))
    _released_since(custody, start)
    challenge_bytes = _canonical_options_challenge(options)

    async def read_challenge():
        async with owner_original(factory) as original:
            challenge = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login", hashlib.sha256(challenge_bytes).digest(), now=clock.now()
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        assert challenge.purpose == "login" and challenge.consumed_at is None
        assert challenge.challenge_bytes == challenge_bytes
        assert challenge.subject_id is challenge.credential_id is challenge.binding_json is None
        return challenge

    challenge = await _canonical_await(factory, read_challenge())
    signed = _assertion(
        private_key=credential_private,
        challenge=challenge_bytes,
        user_handle=user_handle,
        sign_count=sign_count,
    )
    # The existing signer hardcodes the old test ID. Credential ID is not part of
    # its signed authenticator/client-data bytes; select the actual replacement.
    assertion = PasskeyAssertionApi.model_validate_json(
        canonical_bytes(
            signed.model_copy(
                update={"credential_id_b64": base64.b64encode(credential_bytes).decode("ascii")}
            )
        ),
        strict=True,
    )
    assert assertion.signature_b64 == signed.signature_b64
    assert assertion.authenticator_data_b64 == signed.authenticator_data_b64
    assert assertion.client_data_json_b64 == signed.client_data_json_b64
    request = PasskeyAssertionRequest(
        assertion=assertion,
        proof_public_key_p256_jwk_b64=_proof_public_key_b64(session_proof_private),
    )
    return request, challenge


async def _normal_login(
    factory,
    clock,
    service,
    monkeypatch,
    *,
    credential_bytes,
    user_handle,
    credential_private,
    session_proof_private,
    sign_count,
):
    from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder

    request, challenge = await _normal_login_request(
        factory,
        clock,
        service,
        credential_bytes=credential_bytes,
        user_handle=user_handle,
        credential_private=credential_private,
        session_proof_private=session_proof_private,
        sign_count=sign_count,
    )
    custody = owner_custody_for(factory)
    real_verify = WebAuthnCeremonyVerifier.verify_assertion
    real_record = OwnerLockoutLoginRecorder.record_login_in_uow
    genuine, recorded = [], []

    def verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        assert result.user_verified
        assert result.credential_id == credential_bytes
        assert result.new_sign_count == sign_count
        genuine.append(result)
        return result

    async def record(recorder, tx, lease, **kwargs):
        result = await real_record(recorder, tx, lease, **kwargs)
        assert kwargs["challenge"].id == challenge.id
        assert kwargs["credential"].credential_id_bytes == credential_bytes
        assert kwargs["proof_public_key_p256_jwk_json"] == _public_jwk(session_proof_private)
        recorded.append(
            (
                tx,
                lease,
                kwargs["run"],
                kwargs["principal"].admin_session_id,
                kwargs["token_sha256"],
                kwargs["now"],
            )
        )
        return result

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_assertion", verify)
        patch.setattr(OwnerLockoutLoginRecorder, "record_login_in_uow", record)
        start = len(custody["originals"])
        session = await _canonical_await(factory, service.verify_passkey_assertion(request))
    originals = _released_since(custody, start)
    assert type(session) is LoopbackOrLanSessionView and session.access_mode == "loopback"
    assert session.loopback_token is not None and session.proof_nonce is not None
    assert len(genuine) == len(recorded) == 1
    writer, lease, _, _, token_sha256, _ = recorded[0]
    assert any(original is writer for original in originals)
    assert writer.transaction_outcome.state == "committed"
    assert lease._original is writer
    assert token_sha256 == hashlib.sha256(session.loopback_token.encode("ascii")).digest()
    return session, challenge, recorded[0]


async def _read_login_evidence(case, finished, session, challenge, observation, proof_key, sign_count):
    assert session.loopback_token is not None and session.proof_nonce is not None
    writer, _, callback_run, callback_session_id, token_hash, authenticated_at = observation
    assert writer.transaction_outcome.state == "committed" and writer.terminal_release_complete
    assert callback_run == finished
    proof_jwk = _public_jwk(proof_key)
    timestamp = utc_storage(authenticated_at)

    def rows(tx):
        session_row = tuple(
            tx.exec_driver_sql(
                "SELECT p.admin_session_id,p.proof_public_key_p256_jwk_json,"
                "p.current_nonce_sha256,p.issued_at,p.nonce_issued_at,p.revoked_at,"
                "s.household_id,s.subject_id,s.owner_generation,s.profile_version,"
                "s.session_version,s.access_mode,s.authenticated_at,s.revoked_at,"
                "a.credential_id,a.credential_version,a.created_at "
                "FROM loopback_session_proofs AS p "
                "JOIN admin_sessions AS s ON s.id=p.admin_session_id "
                "JOIN webauthn_session_authorities AS a ON a.admin_session_id=s.id "
                "WHERE p.token_sha256=?",
                (token_hash,),
            ).one()
        )
        evidence_row = tuple(
            tx.exec_driver_sql(
                "SELECT admin_session_id,run_id,login_challenge_id,session_proof_key_sha256,"
                "authenticated_at,evidence_json,integrity_key_id,integrity_hmac "
                "FROM owner_lockout_login_evidence WHERE admin_session_id=?",
                (session_row[0],),
            ).one()
        )
        challenge_row = tuple(
            tx.exec_driver_sql(
                "SELECT id,purpose,challenge_sha256,issued_at,expires_at,consumed_at "
                "FROM webauthn_challenges WHERE id=?",
                (str(challenge.id),),
            ).one()
        )
        return session_row, evidence_row, challenge_row

    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(finished.run_id)
            assert run == finished
            assert run.state == "replacement_committed" and run.revision == 4
            assert run.candidate is not None and run.replacement is not None
            packed_session, packed_evidence, packed_challenge = await original.run_sync(rows)
            row = dict(zip(_LOGIN_COLUMNS, packed_evidence, strict=True))
            case.authenticator.require("auth.owner-lockout.login-evidence.v1", row)
            evidence = parse_record(OwnerLockoutLoginEvidenceV1, row["evidence_json"], 16384)
            assert {name: row[name] for name in _LOGIN_COLUMNS[:-2]} == {
                "admin_session_id": evidence.admin_session_id,
                "run_id": evidence.run_id,
                "login_challenge_id": evidence.login_challenge_id,
                "session_proof_key_sha256": bytes.fromhex(evidence.session_proof_key_sha256),
                "authenticated_at": evidence.authenticated_at,
                "evidence_json": evidence.canonical(),
            }
            assert evidence.run_id == str(run.run_id)
            assert evidence.admin_session_id == str(callback_session_id)
            assert evidence.login_challenge_id == str(challenge.id)
            assert evidence.replacement_credential_id == run.replacement.replacement_credential_id
            assert evidence.replacement_credential_id_sha256 == run.candidate.credential_id_sha256
            assert evidence.replacement_credential_version == 1
            assert evidence.recovery_generation == run.reservation.recovery_generation_after == 2
            assert evidence.session_proof_key_sha256 == hashlib.sha256(proof_jwk).hexdigest()
            assert evidence.session_proof_key_sha256 != run.reservation.browser_proof_key_sha256
            assert evidence.run_replacement_evidence_commitment == case.authenticator.commitment(
                "auth.owner-lockout.replacement.v1", run.replacement.canonical()
            )
            assert run.replacement.committed_at <= evidence.authenticated_at == timestamp
            assert packed_session == (
                evidence.admin_session_id,
                proof_jwk,
                hashlib.sha256(session.proof_nonce.encode("ascii")).digest(),
                timestamp,
                timestamp,
                None,
                run.reservation.household_id,
                run.reservation.owner_subject_id,
                run.reservation.owner_generation,
                run.reservation.profile_version,
                1,
                "loopback",
                timestamp,
                None,
                evidence.replacement_credential_id,
                1,
                timestamp,
            )
            assert packed_challenge == (
                str(challenge.id),
                "login",
                challenge.challenge_sha256,
                utc_storage(challenge.issued_at),
                utc_storage(challenge.expires_at),
                timestamp,
            )
            credential = await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                bytes.fromhex(run.candidate.credential_id_sha256), now=case.clock.now()
            )
            assert str(credential.id) == evidence.replacement_credential_id
            assert credential.sign_count == sign_count and credential.last_used_at == authenticated_at
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return evidence

    return await _canonical_await(case.factory, read())


def _only_normal_login_changes(before, after, *, added_evidence):
    assert after.keys() == before.keys()
    for table in before:
        if table not in _ORDINARY_LOGIN_TABLES:
            assert after[table] == before[table]
    for table in (
        "admin_sessions",
        "webauthn_session_authorities",
        "loopback_session_proofs",
        "owner_lockout_login_evidence",
    ):
        assert len(after[table]) == len(before[table]) + added_evidence
        assert set(before[table]).issubset(set(after[table]))
    assert len(after["webauthn_credentials"]) == len(before["webauthn_credentials"])
    assert after["owner_lockout_runs"] == before["owner_lockout_runs"]
    assert after["owner_lockout_qualifications"] == before["owner_lockout_qualifications"] == ()


async def test_actual_replacement_normal_login_records_evidence_without_qualification(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    assert finished.candidate is not None
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_login_evidence"] == ()
    normal_key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(normal_key) != case.recovery_public_jwk
    session, challenge, observation = await _normal_login(
        case.factory,
        case.clock,
        case.make_owner_login(),
        monkeypatch,
        credential_bytes=base64.b64decode(finished.candidate.credential_id_bytes_b64),
        user_handle=base64.b64decode(finished.candidate.user_handle_b64),
        credential_private=ec.derive_private_key(79, ec.SECP256R1()),
        session_proof_private=normal_key,
        sign_count=1,
    )
    evidence = await _read_login_evidence(
        case, finished, session, challenge, observation, normal_key, 1
    )
    assert evidence.schema_version == "tuntun.owner-lockout.login-evidence.v1"
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_normal_login_changes(before, after, added_evidence=1)


async def test_fresh_login_after_tab_loss_and_recovery_expiry_records_second_evidence(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    assert finished.candidate is not None
    credential_bytes = base64.b64decode(finished.candidate.credential_id_bytes_b64)
    user_handle = base64.b64decode(finished.candidate.user_handle_b64)
    credential_private = ec.derive_private_key(79, ec.SECP256R1())
    first_key = ec.generate_private_key(ec.SECP256R1())
    first_session, first_challenge, first_observation = await _normal_login(
        case.factory,
        case.clock,
        case.make_owner_login(),
        monkeypatch,
        credential_bytes=credential_bytes,
        user_handle=user_handle,
        credential_private=credential_private,
        session_proof_private=first_key,
        sign_count=1,
    )
    first = await _read_login_evidence(
        case, finished, first_session, first_challenge, first_observation, first_key, 1
    )
    before_second = dict(await _canonical_await(case.factory, case.snapshot()))
    expires = parse_utc_storage(finished.reservation.expires_at)
    case.clock.advance(expires - case.clock.now() + timedelta(seconds=1))
    assert case.clock.now() > expires
    second_key = ec.generate_private_key(ec.SECP256R1())
    assert _public_jwk(second_key) not in {_public_jwk(first_key), case.recovery_public_jwk}

    # Fresh ordinary client/service: neither old token/key nor recovery key/run ID
    # is an input. Only the persistent passkey and its ordinary user handle remain.
    second_session, second_challenge, second_observation = await _normal_login(
        case.factory,
        case.clock,
        case.make_owner_login(),
        monkeypatch,
        credential_bytes=credential_bytes,
        user_handle=user_handle,
        credential_private=credential_private,
        session_proof_private=second_key,
        sign_count=2,
    )
    second = await _read_login_evidence(
        case, finished, second_session, second_challenge, second_observation, second_key, 2
    )
    assert second.run_id == first.run_id == str(finished.run_id)
    assert second.admin_session_id != first.admin_session_id
    assert second.login_challenge_id != first.login_challenge_id
    assert second.session_proof_key_sha256 != first.session_proof_key_sha256
    assert second.authenticated_at > finished.reservation.expires_at
    assert second_session.loopback_token != first_session.loopback_token
    after_second = dict(await _canonical_await(case.factory, case.snapshot()))
    _only_normal_login_changes(before_second, after_second, added_evidence=1)
    assert len(after_second["owner_lockout_login_evidence"]) == 2
```

## Oracle and custody notes

The callback observer delegates the actual recorder before recording references;
it supplies no verdict or fabricated evidence. Its exact writer must be one of the
actual accepted factory allocations and positively committed/released before
readback. The service's ordinary admission/preflight allocation count is not frozen
by these tests; every original from each ordinary call must still be terminal.

The fixed eight-column SQL projection is sealed and parsed on the caller side.
Cross-worker returns are only tuple/scalar projections. The returned token's actual
SQL session links that evidence to the actual normal login challenge, canonical
replacement credential, session proof JWK/nonce, authentication timestamp and
recovery epoch. No `verify_once` call is made: the original nonce remains current,
qualifications stay empty, and the run's complete stored row remains revision 4.

The allowed mutation set is limited to ordinary rate/challenge/counter/session
tables plus immutable login evidence. All recovery run/snapshot/receipt, factors,
approval, identity and other tables stay byte-identical across each login. Existing
session evidence must remain unchanged when the second entry is appended. Neither
test uses a seeded replacement, a fake verifier result, a seeded login row or an
independent second custody mechanism.

ROOT owns applying, formatting and running this proposal. Passing these two cases
would establish this internal login-evidence slice, not DPoP qualification, public
transport, installed ceremony, family qualification or whole-project completion.
