"""Internal finish-intent proof; never an owner session or recovery-factor grant."""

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
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk,
    canonicalize_p256_jwk_json,
)

_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"
_MAX_PROOF_SKEW_SECONDS = 120
_MAX_ISSUED_AT = 253402300799


@dataclass(frozen=True, slots=True)
class OwnerLockoutProofScope:
    """Trusted caller supplies the authenticated immutable run commitment."""

    run_id: UUID
    immutable_finish_commitment: bytes
    recovery_public_jwk: bytes

    def __post_init__(self) -> None:
        if type(self.run_id) is not UUID or self.run_id.int == 0:
            raise ValueError("owner_lockout_run_id_invalid")
        if (
            type(self.immutable_finish_commitment) is not bytes
            or len(self.immutable_finish_commitment) != 32
        ):
            raise ValueError("owner_lockout_finish_commitment_invalid")
        if canonicalize_p256_jwk_json(self.recovery_public_jwk) != self.recovery_public_jwk:
            raise ValueError("owner_lockout_proof_key_noncanonical")
        _public_key_from_canonical_jwk(self.recovery_public_jwk)


@dataclass(frozen=True, slots=True)
class RecoveryRequestProof:
    payload: bytes
    signature: bytes

    def __post_init__(self) -> None:
        if type(self.payload) is not bytes or not 1 <= len(self.payload) <= 2048:
            raise ValueError("owner_lockout_proof_payload_invalid")
        if type(self.signature) is not bytes or len(self.signature) != 64:
            raise ValueError("owner_lockout_proof_signature_invalid")


def finish_proof_payload(scope: OwnerLockoutProofScope, issued_at: int) -> bytes:
    if type(scope) is not OwnerLockoutProofScope or type(issued_at) is not int:
        raise TypeError("owner_lockout_exact_proof_scope_required")
    if not 0 <= issued_at <= _MAX_ISSUED_AT:
        raise ValueError("owner_lockout_proof_time_invalid")
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.finish-proof.v1",
            "action": "finish",
            "run_id": str(scope.run_id),
            "finish_commitment_sha256": scope.immutable_finish_commitment.hex(),
            "recovery_key_sha256": hashlib.sha256(scope.recovery_public_jwk).hexdigest(),
            "issued_at": issued_at,
        }
    )


class OwnerLockoutFinishProofVerifier:
    """Verify signed intent only; the final writer must independently authorize it."""

    def require_finish(
        self, scope: OwnerLockoutProofScope, proof: RecoveryRequestProof, *, now: datetime
    ) -> None:
        if type(scope) is not OwnerLockoutProofScope or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_proof_required")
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
            raise PermissionError("owner_lockout_proof_invalid") from error
        if type(body) is not dict:
            raise PermissionError("owner_lockout_proof_invalid")
        issued_at = body.get("issued_at")
        if type(issued_at) is not int:
            raise PermissionError("owner_lockout_proof_invalid")
        if not 0 <= issued_at <= _MAX_ISSUED_AT:
            raise PermissionError("owner_lockout_proof_invalid")
        if abs(int(now.timestamp()) - issued_at) > _MAX_PROOF_SKEW_SECONDS:
            raise PermissionError("owner_lockout_proof_expired")
        if proof.payload != finish_proof_payload(scope, issued_at):
            raise PermissionError("owner_lockout_proof_scope_mismatch")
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
            raise PermissionError("owner_lockout_proof_signature_invalid") from error
