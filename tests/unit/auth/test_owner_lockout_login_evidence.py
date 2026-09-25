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
    assert (
        records.parse_login_evidence_columns(_login_row(case, evidence), case.run, case.auth)
        == evidence
    )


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
