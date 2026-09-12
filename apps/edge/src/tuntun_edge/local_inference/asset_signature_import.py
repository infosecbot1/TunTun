"""External Ed25519 signature response import for unsigned asset inventories."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tuntun_edge.local_inference.asset_inventory import (
    ASSET_INVENTORY_SIGNATURE_DOMAIN,
    ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION,
    AssetInventoryError,
    UnsignedAssetInventory,
)

ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION: Final = (
    "tuntun.local-inference-asset-signature-response.v1"
)
ASSET_SIGNATURE_ALGORITHM: Final = "Ed25519"
MAX_SIGNATURE_RESPONSE_BYTES: Final = 4_096
MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991

NON_ESTABLISHED_CLAIMS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "loader_manifest": "not_established",
        "loader_readiness": "not_established",
        "model_quality_claim": "not_made",
        "redistribution": "not_claimed",
        "runtime_loaded": "not_run",
    }
)

_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_RESPONSE_KEYS: Final = (
    "algorithm",
    "external_signing_request_sha256",
    "generation",
    "inventory_body_sha256",
    "non_established_claims",
    "public_key_b64",
    "public_key_sha256",
    "schema_version",
    "signature_b64",
    "signature_domain",
)


class AssetSignatureImportError(RuntimeError):
    """Content-free external asset signature response rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-asset-signature-import-rejected")


@dataclass(frozen=True, slots=True, init=False)
class SignedAssetInventory:
    external_signing_request_bytes: bytes
    external_signing_request_sha256: str
    inventory_body_sha256: str
    inventory_canonical_bytes: bytes
    non_established_claims: Mapping[str, str]
    public_key_b64: str
    public_key_sha256: str
    response_canonical_bytes: bytes
    response_sha256: str
    signature_b64: str
    signature_domain: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise AssetSignatureImportError()

    def to_json_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(self.response_canonical_bytes)


def build_asset_signature_response_bytes(
    *,
    inventory: UnsignedAssetInventory,
    public_key_b64: str,
    signature_b64: str,
) -> bytes:
    try:
        inventory = _require_inventory(inventory)
        public_key_bytes = _decode_canonical_b64(public_key_b64, expected_bytes=32)
        _decode_canonical_b64(signature_b64, expected_bytes=64)
        request = _external_signing_request(inventory)
        generation = _require_generation(request["generation"])
        body: dict[str, object] = {
            "algorithm": ASSET_SIGNATURE_ALGORITHM,
            "external_signing_request_sha256": inventory.external_signing_request_sha256,
            "generation": generation,
            "inventory_body_sha256": inventory.body_sha256,
            "non_established_claims": dict(NON_ESTABLISHED_CLAIMS),
            "public_key_b64": public_key_b64,
            "public_key_sha256": _sha256(public_key_bytes),
            "schema_version": ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION,
            "signature_b64": signature_b64,
            "signature_domain": ASSET_INVENTORY_SIGNATURE_DOMAIN,
        }
        return _canonical_json_bytes(body)
    except AssetSignatureImportError:
        raise
    except (
        AssetInventoryError,
        TypeError,
        ValueError,
        UnicodeEncodeError,
        UnicodeDecodeError,
        RecursionError,
        binascii.Error,
    ):
        raise AssetSignatureImportError() from None


def import_signed_asset_inventory(
    *,
    inventory: UnsignedAssetInventory,
    response_bytes: bytes,
) -> SignedAssetInventory:
    try:
        inventory = _require_inventory(inventory)
        response = _parse_response(response_bytes)
        request = _external_signing_request(inventory)
        public_key_bytes = _decode_canonical_b64(
            response["public_key_b64"],
            expected_bytes=32,
        )
        signature_bytes = _decode_canonical_b64(
            response["signature_b64"],
            expected_bytes=64,
        )
        _require_response_binds_inventory(
            response=response,
            inventory=inventory,
            public_key_bytes=public_key_bytes,
            request_generation=_require_generation(request["generation"]),
        )
        _verify_ed25519_signature(
            public_key_bytes=public_key_bytes,
            signature_bytes=signature_bytes,
            signing_request_bytes=inventory.external_signing_request_bytes,
        )
        return _signed_inventory_from_validated_response(
            inventory=inventory,
            response=response,
            response_bytes=response_bytes,
        )
    except AssetSignatureImportError:
        raise
    except (
        AssetInventoryError,
        TypeError,
        ValueError,
        UnicodeEncodeError,
        UnicodeDecodeError,
        RecursionError,
        binascii.Error,
    ):
        raise AssetSignatureImportError() from None


def _require_inventory(inventory: UnsignedAssetInventory) -> UnsignedAssetInventory:
    if type(inventory) is not UnsignedAssetInventory:
        raise AssetSignatureImportError()
    if (
        type(inventory.canonical_bytes) is not bytes
        or type(inventory.external_signing_request_bytes) is not bytes
        or inventory.body_sha256 != _sha256(inventory.canonical_bytes)
        or inventory.external_signing_request_sha256
        != _sha256(inventory.external_signing_request_bytes)
    ):
        raise AssetSignatureImportError()
    return inventory


def _external_signing_request(inventory: UnsignedAssetInventory) -> dict[str, object]:
    request = inventory.external_signing_request
    _require_exact_keys(
        request,
        (
            "body_schema_version",
            "body_sha256",
            "generation",
            "schema_version",
            "signature_domain",
        ),
    )
    if (
        request["body_sha256"] != inventory.body_sha256
        or request["schema_version"] != ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION
        or request["signature_domain"] != ASSET_INVENTORY_SIGNATURE_DOMAIN
    ):
        raise AssetSignatureImportError()
    _require_generation(request["generation"])
    return request


def _parse_response(response_bytes: bytes) -> dict[str, object]:
    value = _parse_canonical_json(response_bytes, max_bytes=MAX_SIGNATURE_RESPONSE_BYTES)
    response = _require_mapping(value)
    _require_exact_keys(response, _RESPONSE_KEYS)
    return response


def _require_response_binds_inventory(
    *,
    response: dict[str, object],
    inventory: UnsignedAssetInventory,
    public_key_bytes: bytes,
    request_generation: int,
) -> None:
    if (
        response["algorithm"] != ASSET_SIGNATURE_ALGORITHM
        or response["external_signing_request_sha256"] != inventory.external_signing_request_sha256
        or response["generation"] != request_generation
        or response["inventory_body_sha256"] != inventory.body_sha256
        or response["non_established_claims"] != dict(NON_ESTABLISHED_CLAIMS)
        or response["public_key_sha256"] != _sha256(public_key_bytes)
        or response["schema_version"] != ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION
        or response["signature_domain"] != ASSET_INVENTORY_SIGNATURE_DOMAIN
    ):
        raise AssetSignatureImportError()
    _require_digest(response["external_signing_request_sha256"])
    _require_digest(response["inventory_body_sha256"])
    _require_digest(response["public_key_sha256"])
    _require_generation(response["generation"])


def _verify_ed25519_signature(
    *,
    public_key_bytes: bytes,
    signature_bytes: bytes,
    signing_request_bytes: bytes,
) -> None:
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(
            signature_bytes,
            ASSET_INVENTORY_SIGNATURE_DOMAIN.encode("ascii") + b"\0" + signing_request_bytes,
        )
    except (InvalidSignature, TypeError, ValueError):
        raise AssetSignatureImportError() from None


def _signed_inventory_from_validated_response(
    *,
    inventory: UnsignedAssetInventory,
    response: dict[str, object],
    response_bytes: bytes,
) -> SignedAssetInventory:
    public_key_b64 = _require_text(response["public_key_b64"])
    signature_b64 = _require_text(response["signature_b64"])
    public_key_sha256 = _require_digest(response["public_key_sha256"])
    response_sha256 = _sha256(response_bytes)
    signed = object.__new__(SignedAssetInventory)
    object.__setattr__(
        signed,
        "external_signing_request_bytes",
        inventory.external_signing_request_bytes,
    )
    object.__setattr__(
        signed,
        "external_signing_request_sha256",
        inventory.external_signing_request_sha256,
    )
    object.__setattr__(signed, "inventory_body_sha256", inventory.body_sha256)
    object.__setattr__(signed, "inventory_canonical_bytes", inventory.canonical_bytes)
    object.__setattr__(
        signed,
        "non_established_claims",
        MappingProxyType(dict(NON_ESTABLISHED_CLAIMS)),
    )
    object.__setattr__(signed, "public_key_b64", public_key_b64)
    object.__setattr__(signed, "public_key_sha256", public_key_sha256)
    object.__setattr__(signed, "response_canonical_bytes", response_bytes)
    object.__setattr__(signed, "response_sha256", response_sha256)
    object.__setattr__(signed, "signature_b64", signature_b64)
    object.__setattr__(signed, "signature_domain", ASSET_INVENTORY_SIGNATURE_DOMAIN)
    return signed


def _parse_canonical_json(raw: bytes, *, max_bytes: int) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise AssetSignatureImportError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise AssetSignatureImportError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise AssetSignatureImportError()
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except AssetSignatureImportError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise AssetSignatureImportError() from None
    if _canonical_json_bytes(value) != raw:
        raise AssetSignatureImportError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        raise AssetSignatureImportError() from None


def _json_mapping_from_canonical_bytes(value: bytes) -> dict[str, object]:
    parsed = _parse_canonical_json(value, max_bytes=MAX_SIGNATURE_RESPONSE_BYTES)
    return _require_mapping(parsed)


def _require_mapping(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise AssetSignatureImportError()
    return cast(dict[str, object], value)


def _require_exact_keys(value: Mapping[str, object], expected: tuple[str, ...]) -> None:
    if set(value) != set(expected) or len(value) != len(expected):
        raise AssetSignatureImportError()


def _require_text(value: object) -> str:
    if type(value) is not str or not value:
        raise AssetSignatureImportError()
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise AssetSignatureImportError() from None
    return value


def _require_digest(value: object) -> str:
    text = _require_text(value)
    if _DIGEST.fullmatch(text) is None:
        raise AssetSignatureImportError()
    return text


def _require_generation(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise AssetSignatureImportError()
    return value


def _decode_canonical_b64(value: object, *, expected_bytes: int) -> bytes:
    text = _require_text(value)
    try:
        decoded = base64.b64decode(text.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        raise AssetSignatureImportError() from None
    if len(decoded) != expected_bytes or base64.b64encode(decoded).decode("ascii") != text:
        raise AssetSignatureImportError()
    return decoded


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


__all__ = [
    "AssetSignatureImportError",
    "SignedAssetInventory",
    "build_asset_signature_response_bytes",
    "import_signed_asset_inventory",
]
