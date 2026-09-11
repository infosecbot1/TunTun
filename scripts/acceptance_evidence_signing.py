"""Purpose-separated detached Ed25519 signatures for acceptance artifacts."""

from __future__ import annotations

import base64
import binascii
from datetime import UTC, datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_core.adapters.keychain.provider import (
    SecretProvider,
    validate_secret_value,
)

from scripts.evidence import (
    SignerRecord,
    SignerRegistry,
    release_evidence_key_spec_for_service,
    verify_keychain_signer_registry_binding,
)

ACCEPTANCE_SIGNATURE_DOMAIN = b"tuntun:acceptance-evidence:v1\0"
_ACCEPTANCE_REGISTRY_PURPOSE = "acceptance"
_ACCEPTANCE_REPORT_PURPOSE = "acceptance.production"
_SUBORDINATE_PURPOSES = frozenset(
    {
        "bilingual_persona_score",
        "private_data_scan",
        "hardware",
        "live_provider",
    }
)
_MAX_SIGNED_PAYLOAD_BYTES = 4 * 1024 * 1024


class KeychainAcceptanceEvidenceSigner:
    """Sign raw acceptance bytes with one registry-bound Keychain seed."""

    __slots__ = (
        "key_id",
        "purpose",
        "_provider",
        "_service",
        "_account",
    )

    def __init__(
        self,
        *,
        provider: SecretProvider,
        registry: SignerRegistry,
        service: str,
        purpose: str,
        now: datetime,
    ) -> None:
        if (
            type(registry) is not SignerRegistry
            or type(purpose) is not str
            or type(now) is not datetime
            or now.tzinfo is None
        ):
            raise TypeError("production acceptance signer dependencies required")
        registry_purpose = (
            _ACCEPTANCE_REGISTRY_PURPOSE if purpose == _ACCEPTANCE_REPORT_PURPOSE else purpose
        )
        if registry_purpose not in {_ACCEPTANCE_REGISTRY_PURPOSE, *_SUBORDINATE_PURPOSES}:
            raise PermissionError("trusted acceptance signing service is not configured")
        try:
            spec = release_evidence_key_spec_for_service(service, registry_purpose)
        except (TypeError, ValueError, PermissionError):
            raise PermissionError("trusted acceptance signing service is not configured") from None
        verify_keychain_signer_registry_binding(provider, registry, (spec,))
        record = registry.records.get(spec.key_id)
        current = now.astimezone(UTC)
        if (
            record is None
            or record.key_role != "automation"
            or record.purposes != {registry_purpose}
            or record.keychain_service != spec.service
            or record.keychain_account != spec.account
            or record.revoked_at is not None
            or not record.not_before.astimezone(UTC) <= current <= record.not_after.astimezone(UTC)
        ):
            raise PermissionError("trusted acceptance signing service is not configured")
        self.key_id = record.key_id
        self.purpose = purpose
        self._provider = provider
        self._service = spec.service
        self._account = spec.account

    def sign(self, payload: bytes) -> str:
        if type(payload) is not bytes or not 1 <= len(payload) <= _MAX_SIGNED_PAYLOAD_BYTES:
            raise ValueError("acceptance signing payload rejected")
        try:
            seed = validate_secret_value(self._provider.get(self._service, self._account))
            if len(seed) != 32:
                raise ValueError("Ed25519 seed must be 32 bytes")
            private_key = Ed25519PrivateKey.from_private_bytes(seed)
        except Exception as error:
            raise RuntimeError("invalid acceptance evidence signing key") from error
        signature = private_key.sign(ACCEPTANCE_SIGNATURE_DOMAIN + payload)
        return base64.b64encode(signature).decode("ascii")


class AcceptanceEvidenceVerifier:
    """Verify detached acceptance signatures against one frozen signer registry."""

    def __init__(self, registry: SignerRegistry, now: datetime) -> None:
        if type(registry) is not SignerRegistry or type(now) is not datetime or now.tzinfo is None:
            raise TypeError("production acceptance verifier dependencies required")
        self._registry = registry
        self._now = now.astimezone(UTC)

    def purpose_for_key(self, key_id: str) -> str | None:
        record = self._eligible_record(key_id)
        if record is None:
            return None
        purpose = next(iter(record.purposes))
        if purpose == _ACCEPTANCE_REGISTRY_PURPOSE:
            return _ACCEPTANCE_REPORT_PURPOSE
        if purpose in _SUBORDINATE_PURPOSES:
            return purpose
        return None

    def verify(self, payload: bytes, signature: str, key_id: str) -> bool:
        if type(payload) is not bytes or type(signature) is not str:
            return False
        record = self._eligible_record(key_id)
        if record is None or self.purpose_for_key(key_id) is None:
            return False
        try:
            decoded = base64.b64decode(signature, validate=True)
        except (ValueError, binascii.Error):
            return False
        if len(decoded) != 64 or base64.b64encode(decoded).decode("ascii") != signature:
            return False
        try:
            record.public_key.verify(decoded, ACCEPTANCE_SIGNATURE_DOMAIN + payload)
        except (InvalidSignature, TypeError, ValueError):
            return False
        return True

    def _eligible_record(self, key_id: object) -> SignerRecord | None:
        if type(key_id) is not str:
            return None
        record = self._registry.records.get(key_id)
        if (
            record is None
            or record.algorithm != "Ed25519"
            or record.key_role != "automation"
            or len(record.purposes) != 1
            or record.revoked_at is not None
            or not record.not_before.astimezone(UTC)
            <= self._now
            <= record.not_after.astimezone(UTC)
        ):
            return None
        return record


__all__ = [
    "ACCEPTANCE_SIGNATURE_DOMAIN",
    "AcceptanceEvidenceVerifier",
    "KeychainAcceptanceEvidenceSigner",
]
