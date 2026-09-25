# Three actual-login negative cases

2026-09-24. Complete source-only proposal; no Python edits, imports, runtime,
Git, network, installed DB/native authentication, or cleanup operations.
Apply after the narrow helper/fixture additions in
`owner-lockout-login-tests-delta.md`. This adds exactly three cases, not a matrix.

Reuse `_actual_replacement(case, monkeypatch)` unchanged. It produces the actual
reservation/candidate/factors/finish and returns `(finished_run, result)`.
Reuse `_normal_login_request(...)` from the proposed initial login test module:
it calls actual normal options, reads the open canonical login challenge, and
returns a genuine signed ordinary request without issuing the session yet.
The positive `_normal_login` helper is intentionally not used: it asserts a
successful commit and would obscure these writer rollback oracles.

All baselines below are captured **after** normal options and any explicit
fixture corruption. Only `webauthn_rate_limits` may change during denied verify:
the existing admission original commits before crypto/final-writer denial.
The actual login challenge, counter, session/authority/proof, evidence, run and
all other rows must remain byte-identical. The rate row is not merely ignored:
its sole change is checked as the existing request-count increment.

Suggested new file:
`tests/integration/storage/test_owner_lockout_login_negatives.py`.

```python
from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for
from tests.integration.storage.test_owner_lockout_candidate import _closed_allocations
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.integration.storage.test_owner_lockout_login import _normal_login_request
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _replacement_login_request(case, finished, service):
    assert finished.candidate is not None
    return await _normal_login_request(
        case.factory,
        case.clock,
        service,
        credential_bytes=base64.b64decode(finished.candidate.credential_id_bytes_b64),
        user_handle=base64.b64decode(finished.candidate.user_handle_b64),
        credential_private=ec.derive_private_key(79, ec.SECP256R1()),
        session_proof_private=ec.generate_private_key(ec.SECP256R1()),
        sign_count=2,
    )


def _observe_assertion_and_lease(patch):
    real_verify = WebAuthnCeremonyVerifier.verify_assertion
    real_bind = _ClosedEnrollmentLease.bind_original
    genuine, bound = [], []

    def verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        assert result.user_verified and result.new_sign_count == 2
        genuine.append(result)
        return result

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    patch.setattr(WebAuthnCeremonyVerifier, "verify_assertion", verify)
    patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
    return genuine, bound


async def _assert_only_rate_admission_changed(case, before):
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    rate = "webauthn_rate_limits"
    assert {name: rows for name, rows in after.items() if name != rate} == {
        name: rows for name, rows in before.items() if name != rate
    }
    # Actual schema order: source bucket, window start, last request, count.
    # The fixture clock does not move between the two snapshots.
    assert len(before[rate]) == len(after[rate]) == 1
    assert after[rate][0][:3] == before[rate][0][:3]
    assert after[rate][0][3] == before[rate][0][3] + 1
    assert after["owner_lockout_login_evidence"] == ()
    assert after["owner_lockout_qualifications"] == ()


def _flip_mac(value):
    assert type(value) is bytes and len(value) == 32
    return bytes((value[0] ^ 1,)) + value[1:]


async def test_matching_replacement_without_recorder_denies_before_login_mutations(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    # Deliberately use existing ordinary composition with no optional recorder.
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=case.factory,
        clock=case.clock,
        relying_party=case.relying_party,
        local_authentication=case.services.authentication,
        binding_root=case.binding_root,
        binding_key_id=case.binding_key_id,
    )
    request, _ = await _replacement_login_request(case, finished, service)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        genuine, bound = _observe_assertion_and_lease(patch)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_login_recorder_required$"):
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    # Admission, actual crypto preflight, rejected actual final writer.
    _closed_allocations(custody, start, ("committed", "rolled_back", "rolled_back"))
    assert len(genuine) == 1 and bound == []
    assert genuine[0].credential_id == base64.b64decode(
        finished.candidate.credential_id_bytes_b64
    )
    await _assert_only_rate_admission_changed(case, before)


async def test_matching_corrupt_run_is_not_treated_as_unmatched_ordinary_login(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    service = case.make_owner_login()
    request, _ = await _replacement_login_request(case, finished, service)

    def corrupt(tx):
        stored = tx.exec_driver_sql(
            "SELECT integrity_hmac FROM owner_lockout_runs WHERE id=?",
            (str(finished.run_id),),
        ).scalar_one()
        changed = tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET integrity_hmac=? WHERE id=?",
            (_flip_mac(stored), str(finished.run_id)),
        ).rowcount
        assert changed == 1

    # Deliberate test damage, not evidence seeding or a production repair.
    # The indexed reserved credential UUID is untouched; raw reverse match exists.
    await _canonical_await(case.factory, _canonical_sql(case.factory, corrupt, commit=True))
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        genuine, bound = _observe_assertion_and_lease(patch)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_record_authentication_failed$"):
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    originals = _closed_allocations(
        custody, start, ("committed", "rolled_back", "rolled_back")
    )
    assert len(genuine) == len(bound) == 1
    assert bound[0][1] is originals[2]
    assert bound[0][0]._original is originals[2]
    await _assert_only_rate_admission_changed(case, before)


async def test_actual_login_evidence_readback_authentication_failure_rolls_back_writer(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    service = case.make_owner_login()
    request, challenge = await _replacement_login_request(case, finished, service)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    custody = owner_custody_for(case.factory)
    real_row = SqlOwnerLockoutRepository._row
    readbacks = []

    async def row(repository, table, key, value, *, required=True):
        stored = await real_row(repository, table, key, value, required=required)
        if table != "owner_lockout_login_evidence" or stored is None:
            return stored
        assert key == "admin_session_id" and stored["admin_session_id"] == value
        assert stored["run_id"] == str(finished.run_id)
        assert stored["login_challenge_id"] == str(challenge.id)
        assert not readbacks
        # First delegate the actual eight-column INSERT's real SQL readback.
        # Its persisted row is valid; only its returned readback MAC is damaged.
        case.authenticator.require("auth.owner-lockout.login-evidence.v1", stored)
        session_id = stored["admin_session_id"]

        def actual_login_rows(tx):
            return tuple(tx.exec_driver_sql(
                "SELECT "
                "(SELECT consumed_at FROM webauthn_challenges WHERE id=?),"
                "(SELECT sign_count FROM webauthn_credentials WHERE id=?),"
                "(SELECT count(*) FROM admin_sessions WHERE id=?),"
                "(SELECT count(*) FROM webauthn_session_authorities "
                "WHERE admin_session_id=? AND credential_id=?),"
                "(SELECT count(*) FROM loopback_session_proofs WHERE admin_session_id=?),"
                "(SELECT count(*) FROM owner_lockout_login_evidence WHERE admin_session_id=?)",
                (
                    str(challenge.id),
                    finished.reservation.reserved_credential_id,
                    session_id,
                    session_id,
                    finished.reservation.reserved_credential_id,
                    session_id,
                    session_id,
                ),
            ).one())

        actual = await repository._uow.run_sync(actual_login_rows)
        assert actual == (utc_storage(case.clock.now()), 2, 1, 1, 1, 1)
        readbacks.append(repository._uow)
        return {**stored, "integrity_hmac": _flip_mac(stored["integrity_hmac"])}

    with monkeypatch.context() as patch:
        genuine, bound = _observe_assertion_and_lease(patch)
        patch.setattr(SqlOwnerLockoutRepository, "_row", row)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_record_authentication_failed$"):
            await _canonical_await(case.factory, service.verify_passkey_assertion(request))
    originals = _closed_allocations(
        custody, start, ("committed", "rolled_back", "rolled_back")
    )
    assert len(genuine) == len(bound) == len(readbacks) == 1
    assert bound[0][1] is readbacks[0] is originals[2]
    assert bound[0][0]._original is originals[2]
    await _assert_only_rate_admission_changed(case, before)
```

## Exact implementation seams and limits

- Constructor spelling `owner_lockout_login`, lazy `case.make_owner_login()` and
  `_normal_login_request` are the agreed initial test proposal interfaces. The
  absent-recorder case omits that constructor keyword rather than mutating an
  enabled service after construction.
- The repository author confirmed that `record_login_in_uow` calls existing
  `_row("owner_lockout_login_evidence", "admin_session_id", ...)` immediately
  after its real INSERT, then authenticates with `parse_login_evidence_columns`.
  The third test targets that exact seam, delegates all other reads, and proves
  genuine challenge/counter/session/authority/proof/evidence writes had occurred
  in the same actual writer before the denial. It does not stub the recorder,
  skip INSERT, mutate immutable evidence in SQL, or just raise before work.
- The current final-writer design retains three assertion-call originals:
  admission commit, crypto-preflight rollback, final-writer rollback. Check them
  immediately before any after-failure observer. Enabled cases additionally
  prove the sole lease-bound original is that final writer. Existing
  `_canonical_await`, `_canonical_sql` and fixture teardown remain the only
  orchestration/custody mechanisms; no new cleanup owner is introduced.
- The matched-run corruption is intentionally retained in this disposable
  fixture's database until normal fixture teardown. Do not restore/reseal it as
  hidden test cleanup. Its pre-request state is the baseline, so rollback does
  not mean reverting the deliberate pre-request damage.
- These three cases prove neither a valid unmatched login (covered separately)
  nor qualified historical login, missing-schema denial, cancellation, DPoP,
  family qualification, public composition, installed/native authenticator or
  full readiness. They are proposals until ROOT applies and executes them.
