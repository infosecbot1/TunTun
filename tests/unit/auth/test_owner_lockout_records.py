from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import ValidationError
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_proof import OwnerLockoutProofScope
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutCandidateV1,
    OwnerLockoutReplacementEvidenceV1,
    OwnerLockoutReservationV1,
    OwnerLockoutScope,
    RetirementCounts,
    RetirementIntent,
    RetirementMember,
    RetirementSnapshot,
    parse_record,
    require_retirement_capacity,
)
from tuntun_core.services.storage_time import utc_storage


def _record_proof_scope():
    numbers = ec.derive_private_key(73, ec.SECP256R1()).public_key().public_numbers()

    def coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode()

    public = canonical_mapping_bytes(
        {
            "crv": "P-256",
            "kty": "EC",
            "x": coordinate(numbers.x),
            "y": coordinate(numbers.y),
        }
    )
    return OwnerLockoutProofScope(UUID(int=37), bytes(range(32)), public)


def _strict_scope():
    return OwnerLockoutScope(
        installation_epoch_id=str(UUID(int=100)),
        installation_identity_commitment="1" * 64,
        database_genesis_id=str(UUID(int=101)),
        enrollment_closure_id=str(UUID(int=102)),
        original_setup_request_id=None,
        qualified_source_identity_commitment="2" * 64,
        execution_provenance="offline_fixture",
        household_id=str(UUID(int=103)),
        owner_subject_id=str(UUID(int=104)),
        owner_generation=1,
        profile_version=1,
        subject_authority_generation=1,
    )


def _strict_reservation():
    proof_scope = _record_proof_scope()
    now = datetime(2026, 9, 24, tzinfo=UTC)
    scope = _strict_scope()
    handle = hashlib.sha256(
        f"{scope.household_id}:{scope.owner_subject_id}:1:1".encode("ascii"),
    ).digest()
    return OwnerLockoutReservationV1(
        **scope.model_dump(),
        schema_version="tuntun.owner-lockout.reservation.v1",
        run_id=str(proof_scope.run_id),
        idempotency_key=str(UUID(int=105)),
        recovery_generation_before=1,
        recovery_generation_after=2,
        browser_proof_public_key_p256_jwk_json=proof_scope.recovery_public_jwk.decode(),
        browser_proof_key_sha256=hashlib.sha256(proof_scope.recovery_public_jwk).hexdigest(),
        reserved_credential_id=str(UUID(int=106)),
        registration_challenge_id=str(UUID(int=107)),
        rp_id="localhost",
        origin="http://localhost",
        capability="owner_admin",
        user_handle_b64=base64.b64encode(handle).decode(),
        retirement_intent=RetirementIntent(
            snapshot_run_id=str(proof_scope.run_id),
            snapshot_commitment="3" * 64,
            counts=RetirementCounts.from_members(()),
        ),
        created_at=utc_storage(now),
        expires_at=utc_storage(now + timedelta(seconds=120)),
    )


def _strict_candidate():
    reservation = _strict_reservation()
    return OwnerLockoutCandidateV1(
        schema_version="tuntun.owner-lockout.candidate.v1",
        run_id=reservation.run_id,
        reservation_commitment="4" * 64,
        credential_id_bytes_b64=base64.b64encode(b"synthetic-public-id").decode(),
        credential_id_sha256=hashlib.sha256(b"synthetic-public-id").hexdigest(),
        public_key_cose_b64=base64.b64encode(b"shape-only-cose").decode(),
        public_key_sha256=hashlib.sha256(b"shape-only-cose").hexdigest(),
        user_handle_b64=reservation.user_handle_b64,
        initial_sign_count=0,
        transports=("internal",),
        aaguid=str(UUID(int=0)),
        attestation_format="none",
        device_type="single_device",
        backed_up=False,
        rp_id=reservation.rp_id,
        origin=reservation.origin,
        capability="owner_admin",
        credential_version=1,
        registration_challenge_id=reservation.registration_challenge_id,
        registration_challenge_sha256="5" * 64,
        attestation_request_commitment="6" * 64,
        verified_at=reservation.created_at,
        expires_at=reservation.expires_at,
    )


def _strict_replacement():
    reservation, candidate = _strict_reservation(), _strict_candidate()
    return OwnerLockoutReplacementEvidenceV1(
        schema_version="tuntun.owner-lockout.replacement.v1",
        run_id=reservation.run_id,
        binding_commitment="7" * 64,
        replacement_credential_id=reservation.reserved_credential_id,
        replacement_credential_id_sha256=candidate.credential_id_sha256,
        replacement_public_key_sha256=candidate.public_key_sha256,
        replacement_credential_version=1,
        recovery_generation_after=2,
        retirement_receipt_id=str(UUID(int=108)),
        retirement_receipt_commitment="8" * 64,
        replacement_audit_event_id=str(UUID(int=109)),
        enrollment_closure_id=reservation.enrollment_closure_id,
        committed_at=reservation.created_at,
    )


@pytest.mark.parametrize("value", [True, 1.0, "1"])
@pytest.mark.parametrize("replacement", [False, True])
def test_exact_credential_version_rejects_equal_but_noninteger_values(value, replacement):
    record = _strict_replacement() if replacement else _strict_candidate()
    field = "replacement_credential_version" if replacement else "credential_version"
    direct = record.model_dump(mode="python")
    direct[field] = value
    with pytest.raises(ValidationError):
        type(record).model_validate(direct, strict=True)
    ingress = record.model_dump(mode="json")
    ingress[field] = value
    with pytest.raises((ValidationError, PermissionError, ValueError)):
        parse_record(
            type(record), json.dumps(ingress, separators=(",", ":"), sort_keys=True).encode(), 32768
        )


def test_reservation_rejects_curve_invalid_key_even_with_matching_digest():
    record = _strict_reservation().model_dump()
    zero = base64.urlsafe_b64encode(bytes(32)).rstrip(b"=").decode()
    invalid = canonical_mapping_bytes({"crv": "P-256", "kty": "EC", "x": zero, "y": zero})
    record["browser_proof_public_key_p256_jwk_json"] = invalid.decode()
    record["browser_proof_key_sha256"] = hashlib.sha256(invalid).hexdigest()
    with pytest.raises((ValidationError, ValueError, PermissionError)):
        OwnerLockoutReservationV1.model_validate(record, strict=True)


def test_canonical_generation_limit_is_explicit_without_rewriting_sql_range():
    values = _strict_reservation().model_dump()
    values.update(
        recovery_generation_before=MAX_GENERATION - 1, recovery_generation_after=MAX_GENERATION
    )
    supported = OwnerLockoutReservationV1.model_validate(values, strict=True)
    assert parse_record(OwnerLockoutReservationV1, supported.canonical(), 32768) == supported
    values.update(
        recovery_generation_before=MAX_GENERATION, recovery_generation_after=MAX_GENERATION + 1
    )
    with pytest.raises(ValidationError):
        OwnerLockoutReservationV1.model_validate(values, strict=True)


def test_frozen_counts_have_exact_keys_aggregate_and_no_nested_mutation():
    counts = RetirementCounts.from_members(())
    with pytest.raises(ValidationError):
        counts.authentication_grants = 1
    values = counts.model_dump()
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(dict(values, invented=0), strict=True)
    values.pop("authentication_grants")
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(values, strict=True)
    values = dict(counts.model_dump(), authentication_grants=4096, admin_sessions=1)
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(values, strict=True)
    values = _strict_scope().model_dump()
    values["original_setup_request_id"] = str(UUID(int=900))
    with pytest.raises(ValidationError):
        OwnerLockoutScope.model_validate(values, strict=True)


def _capacity_snapshot(count):
    return RetirementSnapshot(
        schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
        run_id=str(UUID(int=37)),
        scope=_strict_scope(),
        recovery_generation=1,
        members=tuple(
            RetirementMember(
                kind="webauthn_credentials",
                locator=str(UUID(int=1000 + index)),
                authority_version=1,
                projection_commitment="a" * 64,
                immutable_projection_commitment="b" * 64,
                lifecycle="live",
            )
            for index in range(count)
        ),
        preserved_owner_state_commitment="c" * 64,
    )


def test_largest_supported_receipt_capacity_and_next_set_deny_before_factor_callback():
    # Binary search is finite (at most13 probes), not a retry/polling loop.
    low, high = 0, 4091
    for _ in range(13):
        if high - low <= 1:
            break
        probe = (low + high) // 2
        try:
            require_retirement_capacity(_capacity_snapshot(probe))
        except PermissionError:
            high = probe
        else:
            low = probe
    assert high == low + 1 and 0 < low < 4090
    require_retirement_capacity(_capacity_snapshot(low))
    factors = []

    def reserve_then_consume(snapshot):
        require_retirement_capacity(snapshot)
        factors.append("synthetic-consumed")

    with pytest.raises(PermissionError, match="owner_lockout_retirement_capacity_exceeded"):
        reserve_then_consume(_capacity_snapshot(high))
    assert factors == []
