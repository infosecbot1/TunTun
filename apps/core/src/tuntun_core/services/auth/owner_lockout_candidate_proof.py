"""Candidate request intent only; never attestation or owner-session authority."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from tuntun_contracts.base import (
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.api.auth_dtos import PasskeyRegistrationApi
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk,
    canonicalize_p256_jwk_json,
)
from tuntun_core.services.auth.owner_lockout_proof import RecoveryRequestProof
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReservationV1,
)

_DOMAIN = b"tuntun.owner-lockout.candidate-proof.v1\x00"
_ATTESTATION_DOMAIN = b"tuntun.owner-lockout.attestation-request.v1\x00"
_MAX_PROOF_SKEW_SECONDS = 120
_MAX_ISSUED_AT = 253402300799


@dataclass(frozen=True, slots=True)
class OwnerLockoutCandidateProofScope:
    """Only authenticated reservation data may construct this internal scope."""

    run_id: UUID
    reservation_commitment: bytes
    recovery_public_jwk: bytes

    def __post_init__(self) -> None:
        if type(self.run_id) is not UUID or self.run_id.int == 0:
            raise ValueError("owner_lockout_run_id_invalid")
        if type(self.reservation_commitment) is not bytes or len(self.reservation_commitment) != 32:
            raise ValueError("owner_lockout_reservation_commitment_invalid")
        if canonicalize_p256_jwk_json(self.recovery_public_jwk) != self.recovery_public_jwk:
            raise ValueError("owner_lockout_proof_key_noncanonical")
        _public_key_from_canonical_jwk(self.recovery_public_jwk)


def candidate_proof_scope(
    reservation: OwnerLockoutReservationV1,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutCandidateProofScope:
    if (
        type(reservation) is not OwnerLockoutReservationV1
        or type(authenticator) is not OwnerLockoutRecordAuthenticator
    ):
        raise TypeError("owner_lockout_exact_reservation_proof_scope_required")
    return OwnerLockoutCandidateProofScope(
        UUID(reservation.run_id),
        bytes.fromhex(
            authenticator.commitment("auth.owner-lockout.reservation.v1", reservation.canonical())
        ),
        reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8"),
    )


def candidate_attestation_bytes(attestation: PasskeyRegistrationApi) -> bytes:
    if type(attestation) is not PasskeyRegistrationApi:
        raise TypeError("owner_lockout_exact_attestation_required")
    raw = canonical_bytes(attestation)
    if not 1 <= len(raw) <= 32768:
        raise ValueError("owner_lockout_attestation_request_size_invalid")
    # Exact class alone is not a model_copy/model_construct validation bypass.
    validated = PasskeyRegistrationApi.model_validate_json(raw, strict=True)
    if canonical_bytes(validated) != raw:
        raise ValueError("owner_lockout_attestation_request_noncanonical")
    return raw


def candidate_proof_payload(
    scope: OwnerLockoutCandidateProofScope,
    attestation: PasskeyRegistrationApi,
    issued_at: int,
) -> bytes:
    if type(scope) is not OwnerLockoutCandidateProofScope or type(issued_at) is not int:
        raise TypeError("owner_lockout_exact_candidate_proof_scope_required")
    if not 0 <= issued_at <= _MAX_ISSUED_AT:
        raise ValueError("owner_lockout_proof_time_invalid")
    raw = candidate_attestation_bytes(attestation)
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.candidate-proof.v1",
            "action": "verify_candidate",
            "run_id": str(scope.run_id),
            "reservation_commitment": scope.reservation_commitment.hex(),
            "recovery_key_sha256": hashlib.sha256(scope.recovery_public_jwk).hexdigest(),
            "attestation_request_sha256": hashlib.sha256(_ATTESTATION_DOMAIN + raw).hexdigest(),
            "issued_at": issued_at,
        }
    )


class OwnerLockoutCandidateProofVerifier:
    """Signed request intent; coordinator must still verify WebAuthn and authorize."""

    def require_candidate(
        self,
        scope: OwnerLockoutCandidateProofScope,
        attestation: PasskeyRegistrationApi,
        proof: RecoveryRequestProof,
        *,
        now: datetime,
    ) -> None:
        if (
            type(scope) is not OwnerLockoutCandidateProofScope
            or type(proof) is not RecoveryRequestProof
            or type(attestation) is not PasskeyRegistrationApi
        ):
            raise TypeError("owner_lockout_exact_candidate_proof_required")
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() != UTC.utcoffset(now):
            raise ValueError("owner_lockout_utc_time_required")
        try:
            body = parse_bounded_json_value(
                proof.payload,
                max_bytes=2048,
                max_depth=2,
                max_containers=2,
                max_structure_tokens=64,
            )
        except ContractParseError as error:
            raise PermissionError("owner_lockout_candidate_proof_invalid") from error
        if type(body) is not dict:
            raise PermissionError("owner_lockout_candidate_proof_invalid")
        issued_at = body.get("issued_at")
        if type(issued_at) is not int or not 0 <= issued_at <= _MAX_ISSUED_AT:
            raise PermissionError("owner_lockout_candidate_proof_invalid")
        if abs(int(now.timestamp()) - issued_at) > _MAX_PROOF_SKEW_SECONDS:
            raise PermissionError("owner_lockout_candidate_proof_expired")
        if proof.payload != candidate_proof_payload(scope, attestation, issued_at):
            raise PermissionError("owner_lockout_candidate_proof_scope_mismatch")
        key = _public_key_from_canonical_jwk(scope.recovery_public_jwk)
        r = int.from_bytes(proof.signature[:32], "big")
        s = int.from_bytes(proof.signature[32:], "big")
        try:
            key.verify(
                encode_dss_signature(r, s),
                _DOMAIN + proof.payload,
                ec.ECDSA(hashes.SHA256()),
            )
        except InvalidSignature as error:
            raise PermissionError("owner_lockout_candidate_proof_signature_invalid") from error
