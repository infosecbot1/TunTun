from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
    SignedTrustedHostAuthorityRecord,
    TrustedHostAuthorityRecord,
)
from tuntun_core.deploy.host_approval import (
    MacOSTargetKeySampler,
    SignedTrustedHostApprovalVerifier,
)

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
OWNER_PRIVATE = Ed25519PrivateKey.generate()
OWNER_PUBLIC = OWNER_PRIVATE.public_key()
TARGET_PRIVATE = ec.generate_private_key(ec.SECP256R1())
TARGET_DER = TARGET_PRIVATE.public_key().public_bytes(
    serialization.Encoding.DER,
    serialization.PublicFormat.SubjectPublicKeyInfo,
)


class Signer:
    def __init__(
        self,
        *,
        present: bool = True,
        private_key: ec.EllipticCurvePrivateKey = TARGET_PRIVATE,
    ) -> None:
        self.present = present
        self.private_key = private_key

    def public_key_der(self, key_id: str) -> bytes:
        assert key_id == MacOSTargetKeySampler.KEY_ID
        if not self.present:
            raise RuntimeError("trusted target key unavailable")
        return self.private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def sign(self, key_id: str, payload: bytes) -> bytes:
        assert key_id == MacOSTargetKeySampler.KEY_ID
        if not self.present:
            raise RuntimeError("trusted target key unavailable")
        return self.private_key.sign(payload, ec.ECDSA(hashes.SHA256()))


def signed_record(
    *,
    target_id: str = "target:opaque-01",
    target_key_sha256: str = sha256(TARGET_DER).hexdigest(),
    generation: int = 7,
    valid_from: datetime = NOW - timedelta(minutes=1),
    valid_until: datetime = NOW + timedelta(days=30),
) -> SignedTrustedHostAuthorityRecord:
    record = TrustedHostAuthorityRecord(
        schema_version="1.0",
        purpose="phase1.household-core.preflight.v1",
        authority_generation=generation,
        target_id=target_id,
        approval_commitment_sha256="a" * 64,
        target_public_key_sha256=target_key_sha256,
        valid_from=valid_from,
        valid_until=valid_until,
        source_policy_sha256="b" * 64,
        execution_closure=DarwinTrustedExecutionClosure(
            platform_id="darwin-arm64",
            system_executable_sha256=DarwinTrustedSystemExecutableDigests(
                uname="c" * 64,
                id="c" * 64,
                fdesetup="c" * 64,
                security="c" * 64,
                route="c" * 64,
                ipconfig="c" * 64,
                stat="c" * 64,
                plutil="c" * 64,
                lsof="c" * 64,
            ),
            python_sha256="c" * 64,
            runtime_manifest_sha256="d" * 64,
            preflight_runtime_tar_sha256="e" * 64,
            native_spawn_bridge_sha256="f" * 64,
        ),
    )
    signature = OWNER_PRIVATE.sign(b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(record))
    return SignedTrustedHostAuthorityRecord(
        record=record,
        owner_key_id="owner:authority:v7",
        signature_b64=base64.b64encode(signature).decode("ascii"),
    )


def verifier(
    envelope: SignedTrustedHostAuthorityRecord,
    signer: Signer | None = None,
) -> SignedTrustedHostApprovalVerifier:
    return SignedTrustedHostApprovalVerifier(
        envelope=envelope,
        pinned_owner_public_key=OWNER_PUBLIC,
        expected_owner_key_id="owner:authority:v7",
        expected_generation=7,
        target_sampler=MacOSTargetKeySampler(signer or Signer()),
        now=lambda: NOW,
        random_bytes=lambda size: b"r" * size,
    )


def test_signed_current_target_is_bound_to_sampled_target_key() -> None:
    approval = verifier(signed_record()).verify_current_target(
        expected_target_id="target:opaque-01"
    )

    assert approval.target_id == "target:opaque-01"
    assert approval.approval_commitment_sha256 == "a" * 64
    assert approval.source_policy_sha256 == "b" * 64
    assert approval.execution_closure.platform_id == "darwin-arm64"


@pytest.mark.parametrize(
    "case",
    ("forged", "stale", "target_mismatch", "wrong_key", "no_target", "purpose", "generation"),
)
def test_forged_stale_mismatched_wrong_key_or_missing_target_is_rejected(case: str) -> None:
    envelope = signed_record()
    signer = Signer()
    if case == "forged":
        envelope = envelope.model_copy(
            update={"signature_b64": base64.b64encode(b"x" * 64).decode("ascii")}
        )
    elif case == "stale":
        envelope = signed_record(valid_from=NOW - timedelta(days=31), valid_until=NOW)
    elif case == "target_mismatch":
        envelope = signed_record(target_id="target:opaque-02")
    elif case == "wrong_key":
        signer = Signer(private_key=ec.generate_private_key(ec.SECP256R1()))
    elif case == "no_target":
        signer = Signer(present=False)
    elif case == "purpose":
        record = envelope.record.model_copy(update={"purpose": "diagnostic.host-probe"})
        signature = OWNER_PRIVATE.sign(
            b"tuntun:trusted-host-authority:v1\0" + canonical_bytes(record)
        )
        envelope = envelope.model_copy(
            update={"record": record, "signature_b64": base64.b64encode(signature).decode("ascii")}
        )
    else:
        envelope = signed_record(generation=6)

    with pytest.raises(RuntimeError, match="trusted owner target unavailable"):
        verifier(envelope, signer).verify_current_target(expected_target_id="target:opaque-01")


def test_diagnostic_probe_receipt_is_rejected_before_authority_verification(tmp_path: Path) -> None:
    path = tmp_path / "authority.json"
    path.write_text(
        '{"$schema":"https://tuntun.local/schemas/evidence/phase1-host-probe.schema.json"}',
    )
    path.chmod(0o600)

    with pytest.raises(RuntimeError, match="trusted host authority schema rejected"):
        SignedTrustedHostApprovalVerifier.load_envelope(path)
