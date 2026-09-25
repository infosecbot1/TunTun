# Owner-lockout login evidence parser implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. ROOT alone edits Python and runs tools; source agents review in parallel.

**Goal:** Extract the authenticated pending-login evidence reader used by the actual ordinary-login producer, without changing qualification policy.
**Architecture:** Keep existing V1 schema and exact six unsigned SQL projections. Authenticate evidence against the committed replacement; retain the stronger qualification-specific upper time/session/key comparisons.
**Tech Stack:** Existing Python venv, Pydantic records, HMAC commitments, pytest.

## Global Constraints

Existing linked worktree only; no Git writes, installs, network, native authentication, installed database/credential, VPN or robot changes. Every runtime: 180-second process-group bound, 512MiB disk floor, max2 groups, unique /private/tmp scratch, bytecode/pytest cache disabled. No manual native cleanup.

## Task1: Standalone authenticated evidence parser

Files: apps/core/src/tuntun_core/services/auth/owner_lockout_records.py and tests/unit/auth/test_owner_lockout_login_evidence.py.

- [x] Write tests below.
- [x] Run bounded existing-venv pytest on the new test module; expected absent-helper test-body failures, not import/setup failures.
- [x] Add helpers below before parse_qualification_columns. Replace only its inline login authentication/parse/projection block with `login = parse_login_evidence_columns(login_row, run, authenticator)`; retain every subsequent comparison unchanged.
- [x] Run new module plus test_owner_lockout_record_links.py and test_owner_lockout_records.py. Expected pass.
- [x] Source review and update checklist. No commit.

### Complete test
```python
from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.services.auth import owner_lockout_records as records
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.unit.auth.test_owner_lockout_record_links import _case, _id, _row, _seal, _validated


def _evidence(case):
    replacement = case.run.replacement
    assert replacement is not None
    return records.OwnerLockoutLoginEvidenceV1(
        schema_version="tuntun.owner-lockout.login-evidence.v1",
        run_id=str(case.run.run_id),
        admin_session_id=_id(901),
        login_challenge_id=_id(902),
        replacement_credential_id=replacement.replacement_credential_id,
        replacement_credential_id_sha256=replacement.replacement_credential_id_sha256,
        replacement_credential_version=1,
        recovery_generation=replacement.recovery_generation_after,
        session_proof_key_sha256="f" * 64,
        run_replacement_evidence_commitment=case.auth.commitment(
            "auth.owner-lockout.replacement.v1", replacement.canonical()
        ),
        authenticated_at=utc_storage(
            parse_utc_storage(replacement.committed_at) + timedelta(days=1)
        ),
    )


def _login_row(case, evidence):
    return _seal(case.auth, "login-evidence", records.login_evidence_columns(evidence))


@pytest.mark.parametrize("state", ["replacement_committed", "replacement_login_verified"])
def test_actual_evidence_parser_accepts_fresh_key_and_later_login(state):
    case = _case()
    if state == "replacement_login_verified":
        case.run = _validated(case.run, state=state, revision=5)
    assert records.parse_run_columns(_row(case, "run"), case.auth) == case.run
    evidence = _evidence(case)
    assert evidence.session_proof_key_sha256 != case.run.reservation.browser_proof_key_sha256
    assert evidence.authenticated_at > case.run.reservation.expires_at
    assert records.parse_login_evidence_columns(
        _login_row(case, evidence), case.run, case.auth
    ) == evidence


@pytest.mark.parametrize(
    "field,value",
    [
        ("run_id", _id(999)),
        ("replacement_credential_id", _id(999)),
        ("replacement_credential_id_sha256", "e" * 64),
        ("recovery_generation", 3),
        ("run_replacement_evidence_commitment", "e" * 64),
        ("authenticated_at", "2020-01-01T00:00:00.000000Z"),
    ],
)
def test_resealed_evidence_still_requires_exact_replacement(field, value):
    case = _case()
    evidence = _validated(_evidence(case), **{field: value})
    with pytest.raises(PermissionError, match="owner_lockout_login_evidence_link_mismatch"):
        records.parse_login_evidence_columns(_login_row(case, evidence), case.run, case.auth)


@pytest.mark.parametrize(
    "field,value",
    [
        ("admin_session_id", _id(999)),
        ("run_id", _id(999)),
        ("login_challenge_id", _id(999)),
        ("session_proof_key_sha256", b"x" * 32),
        ("authenticated_at", "2020-01-01T00:00:00.000000Z"),
        ("unexpected_column", 1),
    ],
)
def test_resealed_evidence_projection_is_exact(field, value):
    case = _case()
    row = _login_row(case, _evidence(case))
    row[field] = value
    row = _seal(case.auth, "login-evidence", row)
    with pytest.raises(PermissionError):
        records.parse_login_evidence_columns(row, case.run, case.auth)


def test_evidence_requires_authentic_mac():
    case = _case()
    row = _login_row(case, _evidence(case))
    row["integrity_hmac"] = b"x" * 32
    with pytest.raises(PermissionError):
        records.parse_login_evidence_columns(row, case.run, case.auth)
```

### Complete new helpers
```python
def login_evidence_columns(evidence: OwnerLockoutLoginEvidenceV1) -> dict[str, object]:
    return {
        "admin_session_id": evidence.admin_session_id,
        "run_id": evidence.run_id,
        "login_challenge_id": evidence.login_challenge_id,
        "session_proof_key_sha256": bytes.fromhex(evidence.session_proof_key_sha256),
        "authenticated_at": evidence.authenticated_at,
        "evidence_json": evidence.canonical(),
    }


def parse_login_evidence_columns(
    row: Mapping[str, object],
    run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutLoginEvidenceV1:
    replacement = run.replacement
    if run.state not in {"replacement_committed", "replacement_login_verified"} or replacement is None:
        raise PermissionError("owner_lockout_login_evidence_state_mismatch")
    authenticator.require("auth.owner-lockout.login-evidence.v1", row)
    login = parse_record(OwnerLockoutLoginEvidenceV1, row["evidence_json"], 16384)
    _require_projection(row, login_evidence_columns(login))
    if (
        login.run_id != str(run.run_id)
        or login.replacement_credential_id != replacement.replacement_credential_id
        or login.replacement_credential_id_sha256 != replacement.replacement_credential_id_sha256
        or login.replacement_credential_version != replacement.replacement_credential_version
        or login.recovery_generation != replacement.recovery_generation_after
        or login.run_replacement_evidence_commitment
        != authenticator.commitment("auth.owner-lockout.replacement.v1", replacement.canonical())
        or login.authenticated_at < replacement.committed_at
    ):
        raise PermissionError("owner_lockout_login_evidence_link_mismatch")
    return login


```

The actual login writer task follows below. ROOT applied the reviewed complete source, verified the finite component, and recorded exact evidence in login-root-verification.md. The parser alone is not genuine login or qualification.

## Task2: Actual ordinary-login writer and closed custody

Source appendices are part of this plan: owner-lockout-login-repository-delta.md (complete repo/port/challenge code) and owner-lockout-login-tests-delta.md (complete native tests/helper/fixture). ROOT reviewed every code block. Internal minor design is preapproved; no installed/public composition enabled.

Files: existing records/ports/challenge/repository/owner_passkeys and fixture/connected test, new owner_lockout_login.py and test_owner_lockout_login.py.

- [x] Apply complete native tests/helper/fixture appendix; run bounded pytest test_owner_lockout_login.py -x; expected missing recorder module after real replacement setup.
- [x] Apply complete repository appendix and recorder below.
- [x] In owner_passkeys import OwnerLockoutLoginRecorder; add keyword-only constructor argument `owner_lockout_login: OwnerLockoutLoginRecorder | None = None`. For configured value require exact type and require_uow_factory(uow_factory); retain self._owner_lockout_login. Replace the original final-writer block only with `principal, token, nonce = await self._commit_normal_login(credential, challenge_record, verified.new_sign_count, proof_key, now)`. Keep original DTO return. Add methods and fixed disabled query below.
- [x] Run both real-login cases, then independently reviewed denial/readback/clock/cancellation/lost-reply tests and inherited ordinary/connected controls in bounded groups.
- [x] Run strict mypy on changed production files, Ruff/format on all changed Python; source review and record exact final checks. No Git commit.

The disabled fixed lookup runs before login mutations and does not treat schema errors as absent. Rate admission already committed, so denial oracle exempts only real rate accounting. Configured zero-match skips evidence/scope checks but retains lease custody. CPU WebAuthn verification remains outside final writer. Scope lease remains bound through commit and positive terminal release; primary exception/lost reply propagates. First DPoP qualification remains separate. No reservation deadline applies to later login; only the actual current ordinary challenge and live session deadlines apply.

### Complete coordinator
```python
"""Borrowed-original recorder for real ordinary replacement-passkey logins."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutRun,
)
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord, WebAuthnCredentialRecord
from tuntun_core.services.storage_time import utc_storage


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class OwnerLockoutLoginRecorder:
    """No allocation, commit, close, qualification or proof-possession claim."""

    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        clock: ClockPort,
        authority: ClosedEnrollmentAuthority,
        authenticator: OwnerLockoutRecordAuthenticator,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if type(authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_exact_authenticator_required")
        authority.require_uow_factory(factory)
        self._factory, self._authority = factory, authority
        self._authenticator = authenticator

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def acquire(self) -> ClosedEnrollmentLease:
        return self._authority.acquire()

    def require_time(
        self, run: OwnerLockoutRun, *, now: datetime, not_before: datetime
    ) -> None:
        if utc_storage(now) < max(run.updated_at, utc_storage(not_before)):
            raise PermissionError("owner_lockout_login_clock_regressed")

    async def find_in_uow(
        self,
        tx: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        *,
        credential_id: UUID,
        now: datetime,
    ) -> OwnerLockoutRun | None:
        run = await tx.owner_lockout.find_replacement_credential_in_uow(credential_id)
        if run is None:
            return None
        if run.state not in {"replacement_committed", "replacement_login_verified"}:
            raise PermissionError("owner_lockout_replacement_not_committed")
        await lease.require_scope_in_uow(tx, run.scope)
        await tx.owner_lockout.require_committed_effects_in_uow(run)
        self.require_time(run, now=now, not_before=now)
        return run

    async def record_login_in_uow(
        self,
        tx: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        *,
        run: OwnerLockoutRun,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        principal: AdminSessionPrincipal,
        token_sha256: bytes,
        proof_public_key_p256_jwk_json: bytes,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1 | None:
        await lease.require_scope_in_uow(tx, run.scope)
        if await tx.owner_lockout.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        await tx.owner_lockout.require_committed_effects_in_uow(run)
        self.require_time(run, now=now, not_before=principal.authenticated_at)
        if run.state == "replacement_login_verified":
            return None
        evidence = await tx.owner_lockout.record_login_in_uow(
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            now=now,
        )
        replacement = run.replacement
        if replacement is None or evidence.run_replacement_evidence_commitment != (
            self._authenticator.commitment(
                "auth.owner-lockout.replacement.v1", replacement.canonical()
            )
        ):
            raise PermissionError("owner_lockout_login_evidence_link_mismatch")
        return evidence
```

### Complete auth-service methods
```python
    async def _commit_normal_login(
        self,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        new_sign_count: int,
        proof_key: bytes,
        now: datetime,
    ) -> tuple[AdminSessionPrincipal, str, str]:
        recorder = self._owner_lockout_login
        if recorder is None:
            async with self._uow_factory() as uow:
                await uow.run_sync(
                    lambda tx: _require_no_unrecorded_lockout_login(tx, credential.id)
                )
                result = await self._produce_login_in_uow(
                    uow, credential, challenge, new_sign_count, proof_key, now
                )
                await uow.commit()
            return result
        with recorder.acquire() as lease:
            original = self._uow_factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            produced: tuple[AdminSessionPrincipal, str, str] | None = None
            try:
                await original.__aenter__()
                run = await recorder.find_in_uow(
                    original, lease, credential_id=credential.id, now=now
                )
                observed = _aware_now(self._clock)
                if run is not None:
                    recorder.require_time(run, now=observed, not_before=now)
                produced = await self._produce_login_in_uow(
                    original, credential, challenge, new_sign_count, proof_key, now
                )
                if run is not None:
                    principal, token, _ = produced
                    evidence_now = _aware_now(self._clock)
                    recorder.require_time(run, now=evidence_now, not_before=observed)
                    await recorder.record_login_in_uow(
                        original,
                        lease,
                        run=run,
                        credential=credential,
                        challenge=challenge,
                        principal=principal,
                        token_sha256=hashlib.sha256(token.encode("ascii")).digest(),
                        proof_public_key_p256_jwk_json=proof_key,
                        now=evidence_now,
                    )
                    final = _aware_now(self._clock)
                    recorder.require_time(run, now=final, not_before=evidence_now)
                    await original.admin_sessions.require_principal_in_uow(principal, final)
                    await original.run_sync(
                        lambda tx: _require_webauthn_session_authority(
                            tx, principal=principal, relying_party=self._rp, now=final
                        )
                    )
                    terminal = _aware_now(self._clock)
                    recorder.require_time(run, now=terminal, not_before=final)
                    if not (
                        principal.authenticated_at <= terminal < principal.idle_expires_at
                        and terminal < principal.absolute_expires_at
                        and challenge.issued_at <= terminal < challenge.expires_at
                    ):
                        raise PermissionError("owner_lockout_login_authority_expired")
                await original.commit()
            except BaseException as error:
                primary = error
            primary = await lease.close_original(original, primary)
            outcome = original.transaction_outcome
            if (
                not original.terminal_release_complete
                or outcome is None
                or not outcome.exit_complete
            ):
                if primary is None:
                    primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
            elif primary is None and outcome.state != "committed":
                primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)
            if produced is None:
                raise RuntimeError("owner_lockout_login_result_missing")
            return produced

    async def _produce_login_in_uow(
        self,
        uow: Any,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        new_sign_count: int,
        proof_key: bytes,
        now: datetime,
    ) -> tuple[AdminSessionPrincipal, str, str]:
        await uow.run_sync(lambda tx: _require_current_owner_credential(tx, credential, now))
        consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
            "login", challenge.challenge_sha256, now=now
        )
        self._require_same_challenge(consumed, challenge)
        await uow.webauthn_credentials.update_sign_count_in_uow(
            credential.id,
            current_sign_count=credential.sign_count,
            new_sign_count=new_sign_count,
            now=now,
        )
        principal = AdminSessionPrincipal(
            admin_session_id=uuid4(),
            household_id=credential.household_id,
            subject_id=credential.subject_id,
            owner_generation=credential.owner_generation,
            profile_version=credential.profile_version,
            session_version=1,
            access_mode="loopback",
            authenticated_at=now,
            idle_expires_at=now + timedelta(seconds=_LOOPBACK_IDLE_SECONDS),
            absolute_expires_at=now + timedelta(seconds=_LOOPBACK_ABSOLUTE_SECONDS),
        )
        await uow.admin_sessions.insert_in_uow(principal, None)
        await uow.run_sync(
            lambda tx: _insert_webauthn_session_authority(
                tx, principal=principal, credential=credential, now=now
            )
        )
        token = "tkn_" + secrets.token_urlsafe(_TOKEN_BYTES)
        nonce = "nonce_" + secrets.token_urlsafe(_NONCE_BYTES)
        await uow.run_sync(
            lambda tx: _insert_loopback_proof(
                tx, principal.admin_session_id, token, nonce, proof_key, now
            )
        )
        return principal, token, nonce

```

### Fixed disabled-composition guard
```python
def _require_no_unrecorded_lockout_login(
    tx: UnitOfWorkProtocol, credential_id: UUID
) -> None:
    if tx.exec_driver_sql(
        "SELECT 1 FROM owner_lockout_runs WHERE reserved_credential_id=? LIMIT 1",
        (str(credential_id),),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_login_recorder_required")


```

## Task3: Preserve referenced history discovered by genuine late-login failure

Actual second login failed 0cc08d with owner_lockout_member_missing. Expired challenge cleanup protects direct registration/login/qualification references but omits frozen snapshot members. Source delta owner-lockout-login-challenge-retention-delta.md is adopted: exact fourth NOT EXISTS snapshot JSON kind+locator predicate, CAST BLOB to TEXT; no history validator weakening, no schema/migration/broad retention change.

Initial diagnostic feaf3e confirmed deletion but overcounted an already-consumed unreferenced fixture challenge. Further1bd33e established that oracle error before cleanup. Corrected test derives the required locators from actual authenticated snapshot plus registration ID and separately creates one unreferenced expired challenge; retain only required history.

- [x] Run corrected precise diagnostic RED, then apply complete source delta.
- [x] Run retention control and original two genuine-login tests GREEN.
- [x] Final affected units/statics/review/pins.

Complete current diagnostic test:
```python
from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_lockout_candidate_connected import _actual_replacement
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _challenge_ids(case):
    return set(
        await _canonical_await(
            case.factory,
            _canonical_sql(
                case.factory,
                lambda tx: tuple(
                    row[0] for row in tx.exec_driver_sql("SELECT id FROM webauthn_challenges")
                ),
            ),
        )
    )


async def test_ordinary_options_cleanup_preserves_recovery_history_but_prunes_unreferenced(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _ = await _actual_replacement(case, monkeypatch)
    existing = await _challenge_ids(case)

    async def frozen_ids():
        async with owner_original(case.factory) as original:
            snapshot = await original.owner_lockout._snapshot(finished)
            frozen = {
                member.locator
                for member in snapshot.members
                if member.kind == "webauthn_challenges"
            }
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return frozen

    frozen = await _canonical_await(case.factory, frozen_ids())
    assert frozen
    referenced = frozen | {finished.reservation.registration_challenge_id}
    assert referenced <= existing
    service = case.make_owner_login()
    first = await _canonical_await(
        case.factory, service.create_passkey_options(PasskeyOptionsRequest())
    )
    unreferenced = (await _challenge_ids(case)) - existing
    assert len(unreferenced) == 1
    expires = max(first.expires_at, parse_utc_storage(finished.reservation.expires_at))
    case.clock.advance(expires - case.clock.now() + timedelta(seconds=1))
    await _canonical_await(case.factory, service.create_passkey_options(PasskeyOptionsRequest()))
    remaining = await _challenge_ids(case)
    assert referenced <= remaining, f"recovery history deleted: {sorted(referenced - remaining)}"
    assert not unreferenced & remaining
```

The diagnostic authenticates the snapshot and derives its exact challenge locators; final tested source is authoritative. Corrected RED3734f9 and GREEN40926d prove the narrow predicate, including unrelated expired cleanup. Negative/boundary/unmatched source appendices are also included in Task2 verification: owner-lockout-login-negative-tests-delta.md, owner-lockout-login-boundaries-delta.md, owner-lockout-login-unmatched-tests-delta.md.
