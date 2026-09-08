from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tuntun_contracts.base import (
    canonical_mapping_bytes,
    parse_bounded_json_value,
    parse_contract_json,
    validate_canonical_base64,
)
from tuntun_contracts.host_approval import SignedTrustedHostAuthorityRecord

from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.config.secure_paths import ensure_private_directory, open_trusted_directory
from tuntun_core.deploy.host_approval import (
    AUTHORITY_RELATIVE_PATH,
    read_owner_only_nofollow_bounded,
)

OWNER_PIN_SERVICE = "tuntun.trust.owner-authority"
OWNER_PIN_ACCOUNT = "current-v1"
TARGET_KEY_ID = "tuntun.local-presence.target-signing.v1"
TARGET_KEY_PRIVATE_SERVICE = "tuntun.local-presence.target-private-key"
TARGET_KEY_PUBLIC_SERVICE = "tuntun.local-presence.target-public-key"
MAX_AUTHORITY_BYTES = 65_536
INSTALLED_AUTHORITY_CANDIDATE_RELATIVE_PATH = Path("trust/trusted-host-authority.json")
_OWNER_KEY_ID_PATTERN = re.compile(r"^owner:authority:v[1-9][0-9]{0,8}$")
_TARGET_ID_PATTERN = re.compile(r"^target:[A-Za-z0-9_-]{8,64}$")


class KeychainSecretProvider(Protocol):
    def exists(self, service: str, account: str) -> bool: ...

    def get(self, service: str, account: str) -> bytes: ...

    def set(self, service: str, account: str, value: bytes) -> None: ...


@dataclass(frozen=True, slots=True)
class CommissioningTrustPin:
    owner_public_key_b64: str
    owner_key_id: str
    authority_generation: int
    opaque_target_id: str


@dataclass(frozen=True, slots=True)
class InstalledAuthorityContainer:
    commissioning_trust_store: MacOSCommissioningTrustStore
    local_presence_keychain_signer: MacOSLocalPresenceSigner


class MacOSCommissioningTrustStore:
    def __init__(self, provider: KeychainSecretProvider) -> None:
        self._provider = provider

    def open_current(self, *, service: str, account: str) -> CommissioningTrustPin:
        if service != OWNER_PIN_SERVICE or account != OWNER_PIN_ACCOUNT:
            raise RuntimeError("trusted owner target unavailable")
        try:
            value = parse_bounded_json_value(
                self._provider.get(service, account),
                max_bytes=4096,
                max_depth=4,
                max_containers=16,
                max_structure_tokens=128,
            )
            if not isinstance(value, dict) or set(value) != {
                "owner_public_key_b64",
                "owner_key_id",
                "authority_generation",
                "opaque_target_id",
            }:
                raise RuntimeError
            owner_public_key_b64 = _strict_owner_public_key_b64(value["owner_public_key_b64"])
            owner_key_id = _strict_owner_key_id(value["owner_key_id"])
            authority_generation = _strict_generation(value["authority_generation"])
            opaque_target_id = _strict_target_id(value["opaque_target_id"])
            return CommissioningTrustPin(
                owner_public_key_b64=owner_public_key_b64,
                owner_key_id=owner_key_id,
                authority_generation=authority_generation,
                opaque_target_id=opaque_target_id,
            )
        except Exception:
            raise RuntimeError("trusted owner target unavailable") from None


class MacOSLocalPresenceSigner:
    def __init__(self, provider: KeychainSecretProvider) -> None:
        self._provider = provider

    def public_key_der(self, key_id: str) -> bytes:
        if key_id != TARGET_KEY_ID:
            raise RuntimeError("trusted target key unavailable")
        try:
            return _read_existing_target_public_key(self._provider)
        except Exception:
            raise RuntimeError("trusted target key unavailable") from None

    def sign(self, key_id: str, payload: bytes) -> bytes:
        if key_id != TARGET_KEY_ID or type(payload) is not bytes:
            raise RuntimeError("trusted target key unavailable")
        try:
            public_raw = _read_existing_target_public_key(self._provider)
            private = _load_private_key(
                self._provider.get(TARGET_KEY_PRIVATE_SERVICE, TARGET_KEY_ID)
            )
            if not hmac.compare_digest(_public_key_der(private), public_raw):
                raise RuntimeError
            return private.sign(payload, ec.ECDSA(hashes.SHA256()))
        except Exception:
            raise RuntimeError("trusted target key unavailable") from None


def production_installed_authority_container(
    home: Path,
    *,
    provider: KeychainSecretProvider | None = None,
) -> InstalledAuthorityContainer:
    _ = home
    keychain = MacOSKeychainSecretProvider() if provider is None else provider
    return InstalledAuthorityContainer(
        commissioning_trust_store=MacOSCommissioningTrustStore(keychain),
        local_presence_keychain_signer=MacOSLocalPresenceSigner(keychain),
    )


def ensure_local_presence_target_key(provider: KeychainSecretProvider) -> bytes:
    try:
        private_raw = _optional_secret(provider, TARGET_KEY_PRIVATE_SERVICE, TARGET_KEY_ID)
        public_raw = _optional_secret(provider, TARGET_KEY_PUBLIC_SERVICE, TARGET_KEY_ID)
        if private_raw is None and public_raw is None:
            private = ec.generate_private_key(ec.SECP256R1())
            private_raw = private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
            public_raw = _public_key_der(private)
            provider.set(TARGET_KEY_PRIVATE_SERVICE, TARGET_KEY_ID, private_raw)
            provider.set(TARGET_KEY_PUBLIC_SERVICE, TARGET_KEY_ID, public_raw)
        elif private_raw is not None and public_raw is None:
            private = _load_private_key(private_raw)
            public_raw = _public_key_der(private)
            provider.set(TARGET_KEY_PUBLIC_SERVICE, TARGET_KEY_ID, public_raw)
        elif private_raw is None:
            raise RuntimeError

        if private_raw is None or public_raw is None:
            raise RuntimeError
        private = _load_private_key(private_raw)
        public = _load_public_key(public_raw)
        derived_public_raw = _public_key_der(private)
        if not hmac.compare_digest(derived_public_raw, public_raw):
            raise RuntimeError
        if not isinstance(public.curve, ec.SECP256R1):
            raise RuntimeError
        return public_raw
    except Exception:
        raise RuntimeError("trusted target key unavailable") from None


def publish_commissioning_trust_pin(
    provider: KeychainSecretProvider,
    *,
    owner_public_key_raw: bytes,
    owner_key_id: str,
    authority_generation: int,
    opaque_target_id: str,
) -> CommissioningTrustPin:
    try:
        payload = canonical_mapping_bytes(
            {
                "authority_generation": _strict_generation(authority_generation),
                "opaque_target_id": _strict_target_id(opaque_target_id),
                "owner_key_id": _strict_owner_key_id(owner_key_id),
                "owner_public_key_b64": _owner_public_key_b64(owner_public_key_raw),
            }
        )
        if provider.exists(OWNER_PIN_SERVICE, OWNER_PIN_ACCOUNT):
            existing = provider.get(OWNER_PIN_SERVICE, OWNER_PIN_ACCOUNT)
            if not hmac.compare_digest(existing, payload):
                raise RuntimeError
        else:
            provider.set(OWNER_PIN_SERVICE, OWNER_PIN_ACCOUNT, payload)
        return MacOSCommissioningTrustStore(provider).open_current(
            service=OWNER_PIN_SERVICE,
            account=OWNER_PIN_ACCOUNT,
        )
    except Exception:
        raise RuntimeError("trusted owner target unavailable") from None


def publish_installed_authority_material(
    home: Path,
    authority_raw: bytes,
    *,
    provider: KeychainSecretProvider | None = None,
    owner_public_key_raw: bytes,
    owner_key_id: str,
    authority_generation: int,
    opaque_target_id: str,
    expected_approval_commitment_sha256: str,
    expected_source_policy_sha256: str,
    expected_execution_closure: object,
) -> SignedTrustedHostAuthorityRecord:
    try:
        keychain = MacOSKeychainSecretProvider() if provider is None else provider
        envelope = parse_contract_json(
            SignedTrustedHostAuthorityRecord,
            authority_raw,
            max_bytes=MAX_AUTHORITY_BYTES,
            require_canonical=True,
        )
        record = envelope.record
        target_public_der = _read_existing_target_public_key(keychain)
        expected_owner_key_id = _strict_owner_key_id(owner_key_id)
        if (
            envelope.owner_key_id != expected_owner_key_id
            or record.authority_generation != _strict_generation(authority_generation)
            or record.target_id != _strict_target_id(opaque_target_id)
            or record.approval_commitment_sha256
            != _strict_sha256(expected_approval_commitment_sha256)
            or record.source_policy_sha256 != _strict_sha256(expected_source_policy_sha256)
            or record.target_public_key_sha256 != hashlib.sha256(target_public_der).hexdigest()
            or _execution_closure_bytes(record.execution_closure)
            != _execution_closure_bytes(expected_execution_closure)
        ):
            raise RuntimeError
        owner_public = Ed25519PublicKey.from_public_bytes(owner_public_key_raw)
        owner_public.verify(
            base64.b64decode(envelope.signature_b64, validate=True),
            envelope.signing_bytes(),
        )
        publish_commissioning_trust_pin(
            keychain,
            owner_public_key_raw=owner_public_key_raw,
            owner_key_id=expected_owner_key_id,
            authority_generation=record.authority_generation,
            opaque_target_id=record.target_id,
        )
        _write_owner_only_authority_file(Path(home) / AUTHORITY_RELATIVE_PATH, authority_raw)
        return envelope
    except Exception:
        raise RuntimeError("trusted owner target unavailable") from None


def _read_existing_target_public_key(provider: KeychainSecretProvider) -> bytes:
    public_raw = provider.get(TARGET_KEY_PUBLIC_SERVICE, TARGET_KEY_ID)
    _load_public_key(public_raw)
    return public_raw


def _optional_secret(
    provider: KeychainSecretProvider,
    service: str,
    account: str,
) -> bytes | None:
    if not provider.exists(service, account):
        return None
    value = provider.get(service, account)
    if type(value) is not bytes:
        raise RuntimeError
    return value


def _load_private_key(raw: bytes) -> ec.EllipticCurvePrivateKey:
    private = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(private, ec.EllipticCurvePrivateKey) or not isinstance(
        private.curve,
        ec.SECP256R1,
    ):
        raise RuntimeError
    return private


def _load_public_key(raw: bytes) -> ec.EllipticCurvePublicKey:
    public = serialization.load_der_public_key(raw)
    if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
        public.curve,
        ec.SECP256R1,
    ):
        raise RuntimeError
    return public


def _public_key_der(private: ec.EllipticCurvePrivateKey) -> bytes:
    return private.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def _owner_public_key_b64(raw: bytes) -> str:
    if type(raw) is not bytes or len(raw) != 32:
        raise RuntimeError
    return base64.b64encode(raw).decode("ascii")


def _strict_owner_public_key_b64(value: object) -> str:
    if type(value) is not str:
        raise RuntimeError
    return validate_canonical_base64(value, expected_bytes=32, label="owner public key")


def _strict_owner_key_id(value: object) -> str:
    if type(value) is not str or _OWNER_KEY_ID_PATTERN.fullmatch(value) is None:
        raise RuntimeError
    return value


def _strict_generation(value: object) -> int:
    if isinstance(value, bool) or type(value) is not int or value < 1:
        raise RuntimeError
    return value


def _strict_target_id(value: object) -> str:
    if type(value) is not str or _TARGET_ID_PATTERN.fullmatch(value) is None:
        raise RuntimeError
    return value


def _strict_sha256(value: object) -> str:
    if (
        type(value) is not str
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise RuntimeError
    return value


def _execution_closure_bytes(value: object) -> bytes:
    dumper = getattr(value, "model_dump", None)
    if not callable(dumper):
        raise RuntimeError
    dumped = dumper(mode="python")
    if not isinstance(dumped, dict):
        raise RuntimeError
    return canonical_mapping_bytes(cast(dict[str, Any], dumped))


def _write_owner_only_authority_file(path: Path, raw: bytes) -> None:
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_AUTHORITY_BYTES:
        raise RuntimeError
    target = Path(path)
    ensure_private_directory(target.parent)
    try:
        existing = read_owner_only_nofollow_bounded(target, MAX_AUTHORITY_BYTES)
    except FileNotFoundError:
        existing = None
    except PermissionError:
        raise RuntimeError from None
    if existing is not None:
        if not hmac.compare_digest(existing, raw):
            raise RuntimeError
        return

    temp_name = f".{target.name}.{secrets.token_hex(8)}.tmp"
    with open_trusted_directory(target.parent) as parent:
        parent.revalidate()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(temp_name, flags, 0o600, dir_fd=parent.fd)
        try:
            written = 0
            view = memoryview(raw)
            while written < len(raw):
                written += os.write(fd, view[written:])
            os.fsync(fd)
        except BaseException:
            try:
                os.close(fd)
            finally:
                with suppress(OSError):
                    os.unlink(temp_name, dir_fd=parent.fd)
            raise
        else:
            os.close(fd)
        os.replace(temp_name, target.name, src_dir_fd=parent.fd, dst_dir_fd=parent.fd)
        os.fsync(parent.fd)
        parent.revalidate()
    if read_owner_only_nofollow_bounded(target, MAX_AUTHORITY_BYTES) != raw:
        raise RuntimeError


__all__ = (
    "CommissioningTrustPin",
    "InstalledAuthorityContainer",
    "MacOSCommissioningTrustStore",
    "MacOSLocalPresenceSigner",
    "OWNER_PIN_ACCOUNT",
    "OWNER_PIN_SERVICE",
    "TARGET_KEY_ID",
    "TARGET_KEY_PRIVATE_SERVICE",
    "TARGET_KEY_PUBLIC_SERVICE",
    "INSTALLED_AUTHORITY_CANDIDATE_RELATIVE_PATH",
    "ensure_local_presence_target_key",
    "publish_installed_authority_material",
    "production_installed_authority_container",
    "publish_commissioning_trust_pin",
)
