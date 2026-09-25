# Four bounded native DPoP qualification failures

2026-09-24. Source-only proposal. No Python file was changed and no import, test,
lint, native, installed, Git, network or cleanup operation was performed for this
note. ROOT applies and verifies the proposed module after the initial three cases.

This adds exactly four cases: absent qualifier, missing genuine login evidence,
proof aging after real qualification, and cancellation of the actual writer after
real qualification. Each compares the complete database snapshot after failure
with its immediate pre-proof baseline and proves the actual original has rolled
back, completed its exit and released native custody. Composed qualifier cases
also observe the real positive lease remain held until original closure.

Source confirmations used:

- The source-applied initial `test_owner_lockout_dpop.py` supplies `_prepared_login`,
  `_proof_rows`, and `_qualification_in_uow`. The first creates a genuine complete
  replacement and ordinary login; the last authenticates run/evidence/receipt/audit
  and reads the exact proof/replay rows from the supplied original.
- Existing `tests/integration/storage/test_owner_lockout_login_negatives.py` uses
  `_canonical_await(factory, _canonical_sql(factory, damage, commit=True))` for
  deliberate bounded damage. Migration 0026's `_IMMUTABLE` list at lines 267–271
  excludes `owner_lockout_login_evidence`; lines 412–415 install its UPDATE-only
  trigger. A pending row can therefore be deleted without bypassing any trigger.
  The proposed missing-evidence case proves schema preservation, removes only the
  exact real row, and compares proof rollback to the resulting damaged baseline.
- Existing `test_owner_lockout_login_boundaries.py` cancels the actual tracked
  writer task after the real producer returns, using `task.cancel()` followed by
  an awaited event. `_canonical_await` owns and settles that worker. This proposal
  follows the same pattern and adds no worker, custody, timeout or cleanup system.
- `owner_custody_for`, `_released_since`, and `require_owner_observation` retain
  and verify the exact factory/original/native registry. `_ClosedEnrollmentLease`
  and `_POSITIVE_QUARANTINE` expose the positive closure facts already used by the
  initial proof cases. The disabled path intentionally acquires no positive lease;
  its genuine ordinary original still must positively prove complete rollback.
- The source-applied coordinator's disabled guard runs before verifier/nonce mutation;
  missing pending evidence denies `owner_lockout_dpop_login_evidence_missing`;
  final stale `iat` denies `loopback_dpop_rejected` caused by the real
  `LoopbackDpopRejected("iat")`. ROOT should preserve these exact boundaries.

## Complete proposed module

Apply as `tests/integration/storage/test_owner_lockout_dpop_negatives.py` after
the initial module exists. The observation wrappers call the genuine verifier,
nonce writer, audit appender, qualifier and lease methods unchanged. Only the
explicit post-qualification boundary hooks introduce failure. No positive record
or verifier result is fabricated.

```python
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from tuntun_core.deploy.installation_ownership import _POSITIVE_QUARANTINE
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth import owner_passkeys as owner_passkeys_module
from tuntun_core.services.auth.dpop import LoopbackDpopRejected, LoopbackDpopVerifier
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import (
    owner_custody_for,
    require_owner_observation,
)
from tests.integration.storage.test_owner_lockout_dpop import (
    _prepared_login,
    _proof_rows,
    _qualification_in_uow,
)
from tests.integration.storage.test_owner_lockout_login import _released_since
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_old_dpop,
    _canonical_sql,
    _public_jwk,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


def _observe_proof_failure(patch, case, finished, key, session, request, *, after_qualify=None):
    from tuntun_core.services.auth.owner_lockout_qualification import (
        OwnerLockoutQualificationService,
    )

    encoded = request.proof.split(".")[1]
    payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
    jti_hash = hashlib.sha256(payload["jti"].encode("utf-8")).digest()
    old_nonce_hash = hashlib.sha256(session.proof_nonce.encode("ascii")).digest()
    observed = SimpleNamespace(
        genuine=[], rotations=[], audits=[], calls=[], completed=[], bound=[], exits=[]
    )
    real_verify = LoopbackDpopVerifier.verify
    real_rotate = owner_passkeys_module._rotate_loopback_nonce
    real_append = AsyncAuditLedger.append
    real_qualify = OwnerLockoutQualificationService.qualify_in_uow
    real_bind = _ClosedEnrollmentLease.bind_original
    real_exit = _ClosedEnrollmentLease.__exit__

    def verify(verifier, proof_request, **kwargs):
        result = real_verify(verifier, proof_request, **kwargs)
        assert proof_request is request
        assert verifier.public_key_jwk_json == _public_jwk(key)
        assert kwargs["expected_nonce_sha256"] == old_nonce_hash
        assert result.token_sha256 == token_hash and result.jti_sha256 == jti_hash
        assert result.iat == payload["iat"]
        observed.genuine.append((result, kwargs["now"]))
        return result

    def rotate(tx, **kwargs):
        result = real_rotate(tx, **kwargs)
        assert kwargs["token_hash"] == token_hash and kwargs["jti_sha256"] == jti_hash
        assert kwargs["current_nonce_sha256"] == old_nonce_hash
        proof, replay = _proof_rows(tx, token_hash, jti_hash)
        proof, replay = dict(proof), dict(replay)
        assert proof["current_nonce_sha256"] != old_nonce_hash
        assert proof["current_nonce_sha256"] == hashlib.sha256(
            kwargs["next_nonce"].encode("ascii")
        ).digest()
        assert replay == {
            "jti_sha256": jti_hash,
            "token_sha256": token_hash,
            "seen_at": utc_storage(kwargs["now"]),
            "expires_at": proof["absolute_expires_at"],
        }
        observed.rotations.append((tx, proof, replay))
        return result

    async def append(ledger, tx, draft, **kwargs):
        result = await real_append(ledger, tx, draft, **kwargs)
        if draft.action_code == "auth.owner_lockout.replacement_login_verified":
            observed.audits.append((tx, draft, result))
        return result

    async def qualify(qualifier, tx, lease, **kwargs):
        assert lease._original is tx and lease._positive in _POSITIVE_QUARANTINE
        assert tx.transaction_outcome.state == "active"
        assert not tx.terminal_release_complete
        assert len(observed.genuine) == len(observed.rotations) == 1
        assert observed.rotations[0][0] is tx._sync
        verification, verified_at = observed.genuine[0]
        assert kwargs["verification"] is verification
        assert kwargs["verified_at"] == verified_at
        observed.calls.append((tx, lease, kwargs))
        result = await real_qualify(qualifier, tx, lease, **kwargs)
        assert result is not None
        assert tx.transaction_outcome.state == "active"
        readback = await _qualification_in_uow(tx, case, finished.run_id, token_hash, jti_hash)
        assert readback.receipt == result
        assert readback.run.state == "replacement_login_verified" and readback.run.revision == 5
        assert readback.proof == observed.rotations[0][1]
        assert readback.replay == observed.rotations[0][2]
        assert result.login_proof_jti_sha256 == jti_hash.hex()
        assert result.login_admin_session_id == str(kwargs["principal"].admin_session_id)
        assert len(observed.audits) == 1 and observed.audits[0][0] is tx
        assert readback.audit == observed.audits[0][1]
        assert readback.audit_row["id"] == str(observed.audits[0][2].receipt_id)
        observed.completed.append((tx, lease, kwargs, readback))
        if after_qualify is not None:
            await after_qualify(tx, lease, kwargs, readback)
        return result

    def bind(lease, original):
        result = real_bind(lease, original)
        observed.bound.append((lease, original))
        return result

    def lease_exit(lease, kind, error, traceback):
        original = lease._original
        outcome = original.transaction_outcome if original is not None else None
        before_exit = (
            lease._positive in _POSITIVE_QUARANTINE,
            original is not None and original.terminal_release_complete,
            outcome is not None and outcome.state == "rolled_back",
            outcome is not None and outcome.exit_complete,
        )
        result = real_exit(lease, kind, error, traceback)
        observed.exits.append(
            (lease, original, before_exit, lease._positive not in _POSITIVE_QUARANTINE)
        )
        return result

    patch.setattr(LoopbackDpopVerifier, "verify", verify)
    patch.setattr(owner_passkeys_module, "_rotate_loopback_nonce", rotate)
    patch.setattr(AsyncAuditLedger, "append", append)
    patch.setattr(OwnerLockoutQualificationService, "qualify_in_uow", qualify)
    patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
    patch.setattr(_ClosedEnrollmentLease, "__exit__", lease_exit)
    return observed


def _require_rollback_custody(case, start, observed, *, leased):
    custody = owner_custody_for(case.factory)
    originals = _released_since(custody, start)
    assert len(originals) == 1
    original = originals[0]
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    if leased:
        assert len(observed.calls) == len(observed.bound) == len(observed.exits) == 1
        writer, lease, _ = observed.calls[0]
        assert writer is original and lease._original is original
        assert observed.bound == [(lease, original)]
        assert observed.exits == [(lease, original, (True, True, True, True), True)]
    else:
        assert observed.calls == observed.bound == observed.exits == []
    # Includes SQLAlchemy/native path-guard and actual registry release checks.
    require_owner_observation(custody)
    return original


async def test_disabled_qualifier_denies_real_replacement_before_nonce_or_replay_write(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login()
    request = _canonical_old_dpop(key, session, case.clock)
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        observed = _observe_proof_failure(patch, case, finished, key, session, request)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_qualifier_required$"):
            await _canonical_await(case.factory, service.verify_once(request))
    _require_rollback_custody(case, start, observed, leased=False)
    assert observed.genuine == observed.rotations == observed.audits == observed.completed == []
    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_missing_real_pending_login_evidence_denies_and_rolls_back_proof(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, challenge, evidence = await _prepared_login(case, monkeypatch)
    intact = dict(await _canonical_await(case.factory, case.snapshot()))

    def remove_exact_evidence(tx):
        schema = tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
            ).fetchall()
        )
        triggers = tuple(
            row[0]
            for row in tx.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name=? ORDER BY name",
                ("owner_lockout_login_evidence",),
            ).fetchall()
        )
        assert triggers == ("owner_lockout_login_evidence_no_update",)
        actual = dict(
            tx.exec_driver_sql(
                "SELECT * FROM owner_lockout_login_evidence WHERE admin_session_id=?",
                (evidence.admin_session_id,),
            ).mappings().one()
        )
        case.authenticator.require("auth.owner-lockout.login-evidence.v1", actual)
        assert actual["evidence_json"] == evidence.canonical()
        assert actual["run_id"] == str(finished.run_id)
        assert actual["login_challenge_id"] == str(challenge.id)
        changed = tx.exec_driver_sql(
            "DELETE FROM owner_lockout_login_evidence "
            "WHERE admin_session_id=? AND run_id=? AND login_challenge_id=?",
            (evidence.admin_session_id, str(finished.run_id), str(challenge.id)),
        ).rowcount
        assert changed == 1
        assert schema == tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
            ).fetchall()
        )

    # Deliberate absence in a disposable native fixture, through the existing
    # original-owning mutation helper; no trigger bypass or positive row seed.
    await _canonical_await(
        case.factory, _canonical_sql(case.factory, remove_exact_evidence, commit=True)
    )
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert len(intact["owner_lockout_login_evidence"]) == 1
    assert before["owner_lockout_login_evidence"] == ()
    assert before.keys() == intact.keys()
    for table in intact:
        if table != "owner_lockout_login_evidence":
            assert before[table] == intact[table]
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(key, session, case.clock)
    custody = owner_custody_for(case.factory)
    with monkeypatch.context() as patch:
        observed = _observe_proof_failure(patch, case, finished, key, session, request)
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^owner_lockout_dpop_login_evidence_missing$"):
            await _canonical_await(case.factory, service.verify_once(request))
    _require_rollback_custody(case, start, observed, leased=True)
    assert len(observed.genuine) == len(observed.rotations) == 1
    assert observed.audits == observed.completed == []
    assert dict(await _canonical_await(case.factory, case.snapshot())) == before


async def test_proof_aging_after_real_qualification_rolls_back_every_write(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(key, session, case.clock)
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)

    async def age_proof(original, lease, kwargs, readback):
        assert original.transaction_outcome.state == "active"
        case.clock.advance(timedelta(seconds=121))
        assert int(case.clock.now().timestamp()) - kwargs["verification"].iat == 121
        assert case.clock.now() < min(session.idle_expires_at, session.absolute_expires_at)
        assert readback.receipt.qualified_at == utc_storage(kwargs["verified_at"])

    with monkeypatch.context() as patch:
        observed = _observe_proof_failure(
            patch, case, finished, key, session, request, after_qualify=age_proof
        )
        start = len(custody["originals"])
        with pytest.raises(PermissionError, match="^loopback_dpop_rejected$") as caught:
            await _canonical_await(case.factory, service.verify_once(request))
    _require_rollback_custody(case, start, observed, leased=True)
    assert isinstance(caught.value.__cause__, LoopbackDpopRejected)
    assert caught.value.__cause__.args == ("iat",)
    assert len(observed.genuine) == len(observed.rotations) == len(observed.audits) == 1
    assert len(observed.completed) == 1
    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_actual_writer_cancellation_after_real_qualification_rolls_back_every_write(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    service = case.make_owner_login(qualify=True)
    request = _canonical_old_dpop(key, session, case.clock)
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)

    async def cancel_writer(original, lease, kwargs, readback):
        assert original.transaction_outcome.state == "active"
        assert lease._original is original
        assert readback.run.state == "replacement_login_verified"
        task = asyncio.current_task()
        assert task is not None
        assert any(actual is original and owner is task for actual, owner in custody["originals"])
        task.cancel()
        await asyncio.Event().wait()
        raise AssertionError("actual proof writer cancellation was swallowed")

    with monkeypatch.context() as patch:
        observed = _observe_proof_failure(
            patch, case, finished, key, session, request, after_qualify=cancel_writer
        )
        start = len(custody["originals"])
        with pytest.raises(asyncio.CancelledError):
            await _canonical_await(case.factory, service.verify_once(request))
    _require_rollback_custody(case, start, observed, leased=True)
    assert len(observed.genuine) == len(observed.rotations) == len(observed.audits) == 1
    assert len(observed.completed) == 1
    assert await _canonical_await(case.factory, case.snapshot()) == before
```

## Finite verification boundary

ROOT should source-review and apply the module against the final initial helper
names, then run only these four cases with the established native fixture runner.
An unexpected failure before the intended boundary is not evidence of that case's
denial behavior. These cases do not cover lost commit replies, malicious proof
variants, every session/credential/scope mutation, or both family writers.
