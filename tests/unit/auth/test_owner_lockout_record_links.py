from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutFactorEvidenceV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReplacementEvidenceV1,
    OwnerLockoutRun,
    RetirementCounts,
    RetirementIntent,
    RetirementMember,
    RetirementReceipt,
    RetirementSnapshot,
    parse_receipt_columns,
    parse_run_columns,
    parse_snapshot_columns,
    run_columns,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial

from tests.unit.auth.test_owner_lockout_records import _strict_candidate, _strict_reservation


def _id(value):
    return str(UUID(int=value))


def _validated(record, **changes):
    return type(record).model_validate({**record.model_dump(), **changes}, strict=True)


def _seal(auth, kind, values):
    result = {
        key: value
        for key, value in values.items()
        if key not in {"integrity_key_id", "integrity_hmac"}
    }
    result["integrity_key_id"], result["integrity_hmac"] = auth.seal(
        f"auth.owner-lockout.{kind}.v1",
        result,
    )
    return result


def _member(kind, number, *, after=False):
    version = 2 if after else 1
    states = {
        "webauthn_credentials": "retired" if after else "live",
        "webauthn_challenges": "consumed" if after else "open",
        "authentication_challenges": "verified",
        "authentication_grants": "retired" if after else "live",
        "local_presence_receipts": "consumed",
    }
    return RetirementMember(
        kind=kind,
        locator=_id(number),
        authority_version=version if kind == "webauthn_credentials" else None,
        projection_commitment=("d" if after else "a") * 64,
        immutable_projection_commitment="b" * 64,
        lifecycle=states[kind],
    )


def _case():
    auth = OwnerLockoutRecordAuthenticator(
        PrivateCommitmentService(
            Task1IdentityKeyMaterial(bytes(range(32)), "record-links-test-key"),
        )
    )
    reservation = _strict_reservation()
    # Recover the exact neutral scope through a valid reserved aggregate.
    reserved = OwnerLockoutRun(
        reservation=reservation,
        candidate=None,
        binding=None,
        factors=None,
        replacement=None,
        state="reserved",
        revision=1,
        updated_at=reservation.created_at,
        closed_at=None,
        close_reason=None,
    )
    snapshot = RetirementSnapshot(
        schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
        run_id=reservation.run_id,
        scope=reserved.scope,
        recovery_generation=1,
        members=(_member("webauthn_credentials", 500),),
        preserved_owner_state_commitment="c" * 64,
    )
    reservation = _validated(
        reservation,
        retirement_intent=RetirementIntent(
            snapshot_run_id=snapshot.run_id,
            snapshot_commitment=auth.commitment(
                "auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()
            ),
            counts=RetirementCounts.from_members(snapshot.members),
        ),
    )
    candidate = _validated(
        _strict_candidate(),
        reservation_commitment=auth.commitment(
            "auth.owner-lockout.reservation.v1",
            reservation.canonical(),
        ),
    )
    from tuntun_core.services.auth.owner_lockout_records import replacement_parameters

    binding = ActionBinding(
        household_id=UUID(reservation.household_id),
        subject_id=UUID(reservation.owner_subject_id),
        proposal_id=UUID(int=501),
        turn_id=UUID(int=502),
        session_id=UUID(int=503),
        idempotency_key=UUID(reservation.idempotency_key),
        action_name="credential.owner_lockout.replace",
        resource_type="credential",
        resource_id=UUID(reservation.reserved_credential_id),
        parameter_commitment=auth.parameter_commitment(
            replacement_parameters(reservation, candidate)
        ),
        policy_version="phase1-v1",
    )
    binding_hash = auth.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding))
    factors = OwnerLockoutFactorEvidenceV1(
        schema_version="tuntun.owner-lockout.factors.v1",
        run_id=reservation.run_id,
        binding_commitment=binding_hash,
        pin_grant_id=_id(510),
        pin_credential_id=_id(511),
        pin_credential_version=1,
        presence_receipt_id=_id(512),
        recovery_code_credential_id=_id(513),
        recovery_code_credential_version=1,
        recovery_challenge_id=_id(514),
        recovery_grant_id=_id(515),
        code_consumed_audit_event_id=_id(516),
        grant_issued_audit_event_id=_id(517),
        consumed_at=reservation.created_at,
        recovery_grant_expires_at=reservation.expires_at,
    )
    owned_numbers = (
        ("webauthn_challenges", UUID(reservation.registration_challenge_id).int),
        ("authentication_challenges", 509),
        ("authentication_grants", 510),
        ("local_presence_receipts", 512),
        ("authentication_challenges", 514),
        ("authentication_grants", 515),
    )
    owned = frozenset((kind, _id(number)) for kind, number in owned_numbers)
    all_numbers = (("webauthn_credentials", 500), *owned_numbers)
    before = tuple(
        sorted((_member(k, n) for k, n in all_numbers), key=lambda m: (m.kind, m.locator))
    )
    after = tuple(
        sorted(
            (_member(k, n, after=True) for k, n in all_numbers), key=lambda m: (m.kind, m.locator)
        )
    )
    receipt = RetirementReceipt(
        schema_version="tuntun.owner-lockout.retirement-receipt.v1",
        receipt_id=_id(520),
        run_id=reservation.run_id,
        snapshot_commitment=reservation.retirement_intent.snapshot_commitment,
        recovery_generation_before=1,
        recovery_generation_after=2,
        retired_at=reservation.created_at,
        before=before,
        after=after,
        consumed_recovery_grant_id=factors.recovery_grant_id,
        consumed_recovery_challenge_id=reservation.registration_challenge_id,
        preserved_owner_state_commitment=snapshot.preserved_owner_state_commitment,
    )
    replacement = OwnerLockoutReplacementEvidenceV1(
        schema_version="tuntun.owner-lockout.replacement.v1",
        run_id=reservation.run_id,
        binding_commitment=binding_hash,
        replacement_credential_id=reservation.reserved_credential_id,
        replacement_credential_id_sha256=candidate.credential_id_sha256,
        replacement_public_key_sha256=candidate.public_key_sha256,
        replacement_credential_version=1,
        recovery_generation_after=2,
        retirement_receipt_id=receipt.receipt_id,
        retirement_receipt_commitment=auth.commitment(
            "auth.owner-lockout.retirement-receipt.v1", receipt.canonical()
        ),
        replacement_audit_event_id=_id(521),
        enrollment_closure_id=reservation.enrollment_closure_id,
        committed_at=reservation.created_at,
    )
    run = OwnerLockoutRun(
        reservation=reservation,
        candidate=candidate,
        binding=binding,
        factors=factors,
        replacement=replacement,
        state="replacement_committed",
        revision=4,
        updated_at=reservation.created_at,
        closed_at=None,
        close_reason=None,
    )
    return SimpleNamespace(auth=auth, run=run, snapshot=snapshot, receipt=receipt, owned=owned)


def _row(case, kind):
    if kind == "run":
        values = run_columns(case.run)
    elif kind == "retirement-snapshot":
        values = {
            "run_id": case.snapshot.run_id,
            "members_json": case.snapshot.canonical(),
            "member_count": len(case.snapshot.members),
        }
    else:
        assert kind == "retirement-receipt"
        values = {
            "id": case.receipt.receipt_id,
            "run_id": case.receipt.run_id,
            "retired_at": case.receipt.retired_at,
            "receipt_json": case.receipt.canonical(),
        }
    return _seal(case.auth, kind, values)


def _read(case, kind, row):
    if kind == "run":
        return parse_run_columns(row, case.auth)
    if kind == "retirement-snapshot":
        return parse_snapshot_columns(row, case.run, case.auth)
    assert kind == "retirement-receipt"
    return parse_receipt_columns(
        row, case.run, case.snapshot, case.auth, allowed_run_owned_locators=case.owned
    )


def _positive(case):
    assert _read(case, "run", _row(case, "run")) == case.run
    assert _read(case, "retirement-snapshot", _row(case, "retirement-snapshot")) == case.snapshot
    assert _read(case, "retirement-receipt", _row(case, "retirement-receipt")) == case.receipt


def test_authenticated_rows_accept_exact_linked_projection():
    _positive(_case())


@pytest.mark.parametrize("kind", ["run", "retirement-snapshot", "retirement-receipt"])
@pytest.mark.parametrize("damage", ["mac", "key", "projection"])
def test_authenticated_row_rejects_mac_key_and_resealed_projection(kind, damage):
    case = _case()
    _positive(case)
    row = _row(case, kind)
    expected = "owner_lockout_record_authentication_failed"
    if damage == "mac":
        row["integrity_hmac"] = bytes([row["integrity_hmac"][0] ^ 1]) + row["integrity_hmac"][1:]
    elif damage == "key":
        row["integrity_key_id"] = "different-test-key"
    else:
        column = {
            "run": "household_id",
            "retirement-snapshot": "member_count",
            "retirement-receipt": "id",
        }[kind]
        row[column] = 2 if column == "member_count" else _id(999)
        row = _seal(case.auth, kind, row)
        case.auth.require(f"auth.owner-lockout.{kind}.v1", row)
        expected = (
            "owner_lockout_run_projection_mismatch"
            if kind == "run"
            else "owner_lockout_evidence_projection_mismatch"
        )
    with pytest.raises(PermissionError, match=f"^{expected}$"):
        _read(case, kind, row)


@pytest.mark.parametrize("damage", ["candidate", "binding", "revision", "expiry", "noncanonical"])
def test_resealed_run_still_requires_strict_phase_links(damage):
    case = _case()
    _positive(case)
    row = _row(case, "run")
    if damage == "candidate":
        payload = json.loads(row["candidate_json"])
        payload["run_id"] = _id(999)
        row["candidate_json"] = canonical_mapping_bytes(payload)
        expected = "owner_lockout_candidate_link_mismatch"
    elif damage == "binding":
        payload = json.loads(row["binding_json"])
        payload["resource_id"] = _id(999)
        row["binding_json"] = canonical_mapping_bytes(payload)
        expected = "owner_lockout_binding_link_mismatch"
    elif damage == "revision":
        row["revision"] = 5
        expected = "owner_lockout_state_revision_invalid"
    elif damage == "expiry":
        payload = json.loads(row["reservation_json"])
        payload["expires_at"] = "2026-09-24T00:01:00.000000Z"
        row["reservation_json"] = canonical_mapping_bytes(payload)
        row["expires_at"] = payload["expires_at"]
        candidate = json.loads(row["candidate_json"])
        candidate["reservation_commitment"] = case.auth.commitment(
            "auth.owner-lockout.reservation.v1",
            row["reservation_json"],
        )
        row["candidate_json"] = canonical_mapping_bytes(candidate)
        assert json.loads(row["candidate_json"])["reservation_commitment"] == case.auth.commitment(
            "auth.owner-lockout.reservation.v1",
            row["reservation_json"],
        )
        assert candidate["verified_at"] < row["expires_at"] < candidate["expires_at"]
        expected = "owner_lockout_candidate_link_mismatch"
    else:
        row["reservation_json"] = b" " + row["reservation_json"]
        expected = "owner_lockout_record_noncanonical"
    row = _seal(case.auth, "run", row)
    case.auth.require("auth.owner-lockout.run.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_run_columns(row, case.auth)


@pytest.mark.parametrize(
    "damage",
    ["scope", "generation", "run", "member", "counts", "commitment", "duplicate", "extra_column"],
)
def test_resealed_snapshot_still_requires_exact_scope_members_and_counts(damage):
    case = _case()
    _positive(case)
    raw = case.snapshot.model_dump(mode="json")
    expected = "owner_lockout_snapshot_link_mismatch"
    if damage == "scope":
        raw["scope"]["installation_epoch_id"] = _id(999)
    elif damage == "generation":
        raw["recovery_generation"] = 2
    elif damage == "run":
        raw["run_id"] = _id(999)
    elif damage == "member":
        raw["members"][0]["projection_commitment"] = "e" * 64
    elif damage == "counts":
        counts = _validated(case.run.reservation.retirement_intent.counts, webauthn_credentials=0)
        intent = _validated(case.run.reservation.retirement_intent, counts=counts)
        case.run = _validated(
            case.run, reservation=_validated(case.run.reservation, retirement_intent=intent)
        )
    elif damage == "commitment":
        intent = _validated(case.run.reservation.retirement_intent, snapshot_commitment="e" * 64)
        case.run = _validated(
            case.run, reservation=_validated(case.run.reservation, retirement_intent=intent)
        )
    elif damage == "duplicate":
        raw["members"].append(dict(raw["members"][0]))
        expected = "owner_lockout_members_invalid"
    else:
        assert damage == "extra_column"
        expected = "owner_lockout_evidence_columns_invalid"
    values = {
        "run_id": raw["run_id"],
        "members_json": canonical_mapping_bytes(raw),
        "member_count": len(raw["members"]),
    }
    if damage == "extra_column":
        values["invented"] = 1
    row = _seal(case.auth, "retirement-snapshot", values)
    case.auth.require("auth.owner-lockout.retirement-snapshot.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_snapshot_columns(row, case.run, case.auth)


@pytest.mark.parametrize(
    "damage", ["run", "owned_set", "prior_member", "immutable", "version", "lifecycle", "order"]
)
def test_resealed_receipt_still_requires_exact_retirement_relation(damage):
    case = _case()
    _positive(case)
    raw = case.receipt.model_dump(mode="json")
    expected = {
        "run": "owner_lockout_receipt_link_mismatch",
        "owned_set": "owner_lockout_receipt_membership_mismatch",
        "prior_member": "owner_lockout_receipt_prior_member_changed",
        "immutable": "owner_lockout_retirement_changed_immutable_authority",
        "version": "owner_lockout_retirement_version_mismatch",
        "lifecycle": "owner_lockout_retirement_lifecycle_mismatch",
        "order": "owner_lockout_receipt_members_invalid",
    }[damage]
    index = next(
        i for i, member in enumerate(raw["before"]) if member["kind"] == "webauthn_credentials"
    )
    if damage == "run":
        raw["run_id"] = _id(999)
    elif damage == "owned_set":
        case.owned = frozenset(sorted(case.owned)[1:])
    elif damage == "prior_member":
        raw["before"][index]["projection_commitment"] = "e" * 64
    elif damage == "immutable":
        raw["after"][index]["immutable_projection_commitment"] = "e" * 64
    elif damage == "version":
        raw["after"][index]["authority_version"] = 1
    elif damage == "lifecycle":
        raw["after"][index]["lifecycle"] = "live"
    else:
        raw["before"].reverse()
        raw["after"].reverse()
    encoded = canonical_mapping_bytes(raw)
    replacement = _validated(
        case.run.replacement,
        retirement_receipt_commitment=case.auth.commitment(
            "auth.owner-lockout.retirement-receipt.v1",
            encoded,
        ),
    )
    case.run = _validated(case.run, replacement=replacement)
    # The enclosing run remains an authenticated, phase-valid aggregate.
    assert parse_run_columns(_row(case, "run"), case.auth) == case.run
    row = _seal(
        case.auth,
        "retirement-receipt",
        {
            "id": raw["receipt_id"],
            "run_id": raw["run_id"],
            "retired_at": raw["retired_at"],
            "receipt_json": encoded,
        },
    )
    case.auth.require("auth.owner-lockout.retirement-receipt.v1", row)
    with pytest.raises((PermissionError, ValidationError), match=expected):
        parse_receipt_columns(
            row, case.run, case.snapshot, case.auth, allowed_run_owned_locators=case.owned
        )
