from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider

from scripts.acceptance_evidence_signing import (
    ACCEPTANCE_SIGNATURE_DOMAIN,
    AcceptanceEvidenceVerifier,
    KeychainAcceptanceEvidenceSigner,
)
from scripts.evidence import SignerRecord, SignerRegistry, canonical

NOW = datetime(2026, 9, 11, 12, 0, tzinfo=UTC)


def _registry(
    private_key: Ed25519PrivateKey,
    *,
    purpose: str = "acceptance",
    revoked_at: datetime | None = None,
    key_id: str = "acceptance-v1",
    service: str = "tuntun.release.acceptance",
) -> SignerRegistry:
    public = private_key.public_key()
    raw = public.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return SignerRegistry(
        {
            key_id: SignerRecord(
                key_id=key_id,
                algorithm="Ed25519",
                public_key=public,
                public_key_bytes=raw,
                key_role="automation",
                purposes=frozenset({purpose}),
                not_before=NOW - timedelta(minutes=1),
                not_after=NOW + timedelta(minutes=1),
                revoked_at=revoked_at,
                keychain_service=service,
                keychain_account="ed25519-v1",
            )
        }
    )


def _signature(private_key: Ed25519PrivateKey, payload: bytes) -> str:
    return base64.b64encode(private_key.sign(ACCEPTANCE_SIGNATURE_DOMAIN + payload)).decode("ascii")


def test_production_acceptance_verifier_uses_domain_key_lifecycle_and_purpose_alias() -> None:
    private_key = Ed25519PrivateKey.from_private_bytes(bytes([31]) * 32)
    payload = b'{"candidate":"bound"}'
    verifier = AcceptanceEvidenceVerifier(_registry(private_key), NOW)

    assert verifier.verify(payload, _signature(private_key, payload), "acceptance-v1")
    assert verifier.purpose_for_key("acceptance-v1") == "acceptance.production"

    assert not verifier.verify(payload + b" ", _signature(private_key, payload), "acceptance-v1")
    assert not verifier.verify(payload, "not-base64", "acceptance-v1")
    assert not verifier.verify(payload, _signature(private_key, payload), "missing-v1")


@pytest.mark.parametrize(
    "registry",
    (
        lambda key: _registry(key, purpose="security"),
        lambda key: _registry(key, revoked_at=NOW),
    ),
)
def test_production_acceptance_verifier_rejects_wrong_purpose_or_revoked_key(
    registry: object,
) -> None:
    private_key = Ed25519PrivateKey.from_private_bytes(bytes([32]) * 32)
    payload = b'{"candidate":"bound"}'
    verifier = AcceptanceEvidenceVerifier(registry(private_key), NOW)  # type: ignore[operator]

    assert verifier.purpose_for_key("acceptance-v1") is None
    assert not verifier.verify(payload, _signature(private_key, payload), "acceptance-v1")


@pytest.mark.parametrize(
    ("signing_purpose", "registry_purpose", "key_id", "service"),
    (
        (
            "acceptance.production",
            "acceptance",
            "acceptance-v1",
            "tuntun.release.acceptance",
        ),
        (
            "hardware",
            "hardware",
            "hardware-evidence-v1",
            "tuntun.release.hardware-evidence",
        ),
    ),
)
def test_keychain_acceptance_signer_is_registry_bound_and_domain_separated(
    signing_purpose: str,
    registry_purpose: str,
    key_id: str,
    service: str,
) -> None:
    seed = bytes([51 + len(registry_purpose)]) * 32
    private_key = Ed25519PrivateKey.from_private_bytes(seed)
    provider = InMemorySecretProvider()
    provider.set(service, "ed25519-v1", seed)
    registry = _registry(
        private_key,
        purpose=registry_purpose,
        key_id=key_id,
        service=service,
    )

    signer = KeychainAcceptanceEvidenceSigner(
        provider=provider,
        registry=registry,
        service=service,
        purpose=signing_purpose,
        now=NOW,
    )
    payload = b'{"candidate":"bound"}'
    signature = signer.sign(payload)

    assert signer.key_id == key_id
    assert signer.purpose == signing_purpose
    assert AcceptanceEvidenceVerifier(registry, NOW).verify(payload, signature, key_id)
    assert not AcceptanceEvidenceVerifier(registry, NOW).verify(
        b'{"candidate":"other"}', signature, key_id
    )


def test_keychain_acceptance_signer_rejects_wrong_service_or_registry_material() -> None:
    seed = bytes([61]) * 32
    private_key = Ed25519PrivateKey.from_private_bytes(seed)
    provider = InMemorySecretProvider()
    provider.set("tuntun.release.acceptance", "ed25519-v1", seed)

    with pytest.raises(PermissionError, match="signing service"):
        KeychainAcceptanceEvidenceSigner(
            provider=provider,
            registry=_registry(private_key),
            service="tuntun.release.security",
            purpose="acceptance.production",
            now=NOW,
        )

    other_key = Ed25519PrivateKey.from_private_bytes(bytes([62]) * 32)
    with pytest.raises(RuntimeError, match="registry binding"):
        KeychainAcceptanceEvidenceSigner(
            provider=provider,
            registry=_registry(other_key),
            service="tuntun.release.acceptance",
            purpose="acceptance.production",
            now=NOW,
        )


@pytest.mark.parametrize(
    "purpose",
    ("bilingual_persona_score", "private_data_scan", "hardware", "live_provider"),
)
def test_release_signer_registry_loads_each_production_acceptance_purpose(purpose: str) -> None:
    private_key = Ed25519PrivateKey.from_private_bytes(bytes([41 + len(purpose)]) * 32)
    public = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    registry = SignerRegistry.load_bytes(
        Path("security/schemas/evidence-signers-v1.schema.json").read_bytes(),
        canonical(
            {
                "schema_version": "tuntun.evidence-signers.v1",
                "signers": [
                    {
                        "algorithm": "Ed25519",
                        "key_id": f"{purpose}-v1",
                        "key_role": "automation",
                        "not_after": (NOW + timedelta(minutes=1)).isoformat(),
                        "not_before": (NOW - timedelta(minutes=1)).isoformat(),
                        "public_key_b64": base64.b64encode(public).decode("ascii"),
                        "purposes": [purpose],
                        "revoked_at": None,
                    }
                ],
            }
        ),
    )

    assert registry.records[f"{purpose}-v1"].purposes == {purpose}
