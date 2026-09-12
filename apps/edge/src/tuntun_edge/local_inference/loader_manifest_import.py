"""Import externally signed loader manifests and assemble offline bundle bytes."""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import re
import stat
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tuntun_edge.local_inference.asset_signature_import import SignedAssetInventory
from tuntun_edge.local_inference.bundle import (
    ACTIVE_CONFIG_RELATIVE_PATH,
    CONTROL_FLOW_ERRORS,
    LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    MANIFEST_RELATIVE_PATH,
    MAX_ACTIVE_CONFIG_BYTES,
    MAX_BUNDLE_BYTES,
    MAX_MANIFEST_BYTES,
    MAX_MODEL_FILE_BYTES,
    MAX_PUBLIC_KEY_BYTES,
    MAX_TOTAL_MODEL_BYTES,
    MAX_ZIP_ENTRIES,
    TRUST_KEY_RELATIVE_PATH,
)
from tuntun_edge.local_inference.loader_manifest_request import (
    LOADER_MANIFEST_SIGNING_REQUEST_SCHEMA_VERSION,
    MAX_LOADER_MANIFEST_REQUEST_BYTES,
    NON_ESTABLISHED_CLAIMS,
    LoaderManifestArtifactPayload,
    UnsignedLoaderManifestRequest,
    build_loader_manifest_signing_request,
)

LOADER_MANIFEST_IMPORT_RESPONSE_SCHEMA_VERSION: Final = (
    "tuntun.local-inference-loader-manifest-import-response.v1"
)
LOADER_MANIFEST_IMPORT_ALGORITHM: Final = "Ed25519"
MAX_LOADER_MANIFEST_IMPORT_RESPONSE_BYTES: Final = 8_192
MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991
FIXED_ZIP_DATE_TIME: Final = (1980, 1, 1, 0, 0, 0)
ZIP_REGULAR_FILE_EXTERNAL_ATTR: Final = (stat.S_IFREG | 0o400) << 16

_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_RELATIVE_MODEL_PATH: Final = re.compile(
    r"^models/[a-z0-9][a-z0-9._-]{0,62}/[0-9a-f]{40,64}/[A-Za-z0-9_.-]+\.(?:onnx|json)$"
)
_RESPONSE_KEYS: Final = (
    "active_config_body_sha256",
    "active_config_envelope_sha256",
    "active_config_signature_b64",
    "active_config_signature_domain",
    "active_config_signature_payload_sha256",
    "algorithm",
    "generation",
    "loader_manifest_signing_request_sha256",
    "manifest_body_sha256",
    "manifest_envelope_sha256",
    "manifest_signature_b64",
    "manifest_signature_domain",
    "manifest_signature_payload_sha256",
    "non_established_claims",
    "public_key_b64",
    "public_key_sha256",
    "schema_version",
)
_REQUEST_KEYS: Final = (
    "generation",
    "inventory_body_sha256",
    "inventory_external_signing_request_sha256",
    "inventory_public_key_sha256",
    "inventory_signature_response_sha256",
    "manifest_body_sha256",
    "non_established_claims",
    "schema_version",
    "signature_domain",
    "signature_payload_kind",
    "signature_payload_sha256",
)


class LoaderManifestImportError(RuntimeError):
    """Content-free external loader-manifest response rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-loader-manifest-import-rejected")


@dataclass(frozen=True, slots=True, init=False)
class ImportedLoaderManifestResponse:
    active_config_body_canonical_bytes: bytes
    active_config_body_sha256: str
    active_config_envelope_bytes: bytes
    active_config_envelope_sha256: str
    active_config_signature_b64: str
    generation: int
    loader_manifest_signing_request_bytes: bytes
    loader_manifest_signing_request_sha256: str
    manifest_body_canonical_bytes: bytes
    manifest_body_sha256: str
    manifest_envelope_bytes: bytes
    manifest_envelope_sha256: str
    manifest_signature_b64: str
    public_key_b64: str
    public_key_bytes: bytes
    public_key_sha256: str
    response_canonical_bytes: bytes
    response_sha256: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise LoaderManifestImportError()

    def to_active_config_body_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(
            self.active_config_body_canonical_bytes,
            max_bytes=MAX_ACTIVE_CONFIG_BYTES,
        )

    def to_active_config_envelope_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(
            self.active_config_envelope_bytes,
            max_bytes=MAX_ACTIVE_CONFIG_BYTES,
        )

    def to_manifest_body_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(
            self.manifest_body_canonical_bytes,
            max_bytes=MAX_MANIFEST_BYTES,
        )

    def to_manifest_envelope_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(
            self.manifest_envelope_bytes,
            max_bytes=MAX_MANIFEST_BYTES,
        )

    def to_response_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(
            self.response_canonical_bytes,
            max_bytes=MAX_LOADER_MANIFEST_IMPORT_RESPONSE_BYTES,
        )


@dataclass(frozen=True, slots=True, init=False)
class AssembledLocalInferenceBundle:
    bundle_bytes: bytes
    bundle_sha256: str
    generation: int
    manifest_sha256: str
    member_sha256s: Mapping[str, str]
    member_sizes: Mapping[str, int]
    relative_paths: tuple[str, ...]
    trust_key_sha256: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise LoaderManifestImportError()


@dataclass(frozen=True, slots=True)
class _RequestContext:
    generation: int
    inventory_public_key_sha256: str
    manifest_body: dict[str, object]
    manifest_body_canonical_bytes: bytes
    manifest_body_sha256: str
    signing_request_bytes: bytes
    signing_request_sha256: str
    signature_payload_bytes: bytes
    signature_payload_sha256: str


def import_signed_loader_manifest_response(
    *,
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
    request: UnsignedLoaderManifestRequest,
    response_bytes: bytes,
    signed_inventory: SignedAssetInventory,
) -> ImportedLoaderManifestResponse:
    try:
        expected_request = build_loader_manifest_signing_request(
            artifact_payloads=artifact_payloads,
            signed_inventory=signed_inventory,
        )
        context = _require_request(request, expected_request=expected_request)
        response = _parse_response(response_bytes)
        public_key_bytes = _decode_canonical_b64(
            response["public_key_b64"],
            expected_bytes=MAX_PUBLIC_KEY_BYTES,
        )
        manifest_signature = _decode_canonical_b64(
            response["manifest_signature_b64"],
            expected_bytes=64,
        )
        active_signature = _decode_canonical_b64(
            response["active_config_signature_b64"],
            expected_bytes=64,
        )
        public_key_sha256 = _sha256(public_key_bytes)
        public_key_b64 = _require_text(response["public_key_b64"])
        manifest_signature_b64 = _require_text(response["manifest_signature_b64"])
        active_signature_b64 = _require_text(response["active_config_signature_b64"])

        _require_response_binds_request(
            response=response,
            context=context,
            public_key_sha256=public_key_sha256,
        )
        _verify_signature(
            public_key_bytes=public_key_bytes,
            signature=manifest_signature,
            domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
            body_canonical_bytes=context.manifest_body_canonical_bytes,
        )
        manifest_envelope_bytes = _signed_envelope_bytes(
            domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
            body=context.manifest_body,
            signature_b64=manifest_signature_b64,
        )
        active_body = _active_config_body(
            generation=context.generation,
            manifest_sha256=_sha256(manifest_envelope_bytes),
            trust_key_sha256=public_key_sha256,
        )
        active_body_bytes = _canonical_json_bytes(active_body)
        _verify_signature(
            public_key_bytes=public_key_bytes,
            signature=active_signature,
            domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
            body_canonical_bytes=active_body_bytes,
        )
        active_envelope_bytes = _signed_envelope_bytes(
            domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
            body=active_body,
            signature_b64=active_signature_b64,
        )
        _require_derived_response_digests(
            response=response,
            active_body_bytes=active_body_bytes,
            active_envelope_bytes=active_envelope_bytes,
            manifest_envelope_bytes=manifest_envelope_bytes,
        )
        return _new_imported_response(
            active_config_body_canonical_bytes=active_body_bytes,
            active_config_envelope_bytes=active_envelope_bytes,
            active_config_signature_b64=active_signature_b64,
            context=context,
            manifest_envelope_bytes=manifest_envelope_bytes,
            manifest_signature_b64=manifest_signature_b64,
            public_key_b64=public_key_b64,
            public_key_bytes=public_key_bytes,
            public_key_sha256=public_key_sha256,
            response_canonical_bytes=response_bytes,
        )
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        pass
    raise LoaderManifestImportError()


def assemble_local_inference_bundle_bytes(
    *,
    imported: ImportedLoaderManifestResponse,
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
    request: UnsignedLoaderManifestRequest,
    signed_inventory: SignedAssetInventory,
) -> AssembledLocalInferenceBundle:
    try:
        checked = _require_imported_response(imported)
        rebound = import_signed_loader_manifest_response(
            artifact_payloads=artifact_payloads,
            request=request,
            response_bytes=checked.response_canonical_bytes,
            signed_inventory=signed_inventory,
        )
        _require_same_imported_response(checked, rebound)
        members = _bundle_members(checked, artifact_payloads)
        bundle_bytes = _zip_stored_bytes(members)
        if not 1 <= len(bundle_bytes) <= MAX_BUNDLE_BYTES:
            raise LoaderManifestImportError()
        return _new_assembled_bundle(
            bundle_bytes=bundle_bytes,
            generation=checked.generation,
            manifest_sha256=checked.manifest_envelope_sha256,
            members=members,
            trust_key_sha256=checked.public_key_sha256,
        )
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        pass
    raise LoaderManifestImportError()


def _require_same_imported_response(
    candidate: ImportedLoaderManifestResponse,
    expected: ImportedLoaderManifestResponse,
) -> None:
    if type(candidate) is not ImportedLoaderManifestResponse:
        raise LoaderManifestImportError()
    if type(expected) is not ImportedLoaderManifestResponse:
        raise LoaderManifestImportError()
    for field_name in (
        "active_config_body_canonical_bytes",
        "active_config_body_sha256",
        "active_config_envelope_bytes",
        "active_config_envelope_sha256",
        "active_config_signature_b64",
        "generation",
        "loader_manifest_signing_request_bytes",
        "loader_manifest_signing_request_sha256",
        "manifest_body_canonical_bytes",
        "manifest_body_sha256",
        "manifest_envelope_bytes",
        "manifest_envelope_sha256",
        "manifest_signature_b64",
        "public_key_b64",
        "public_key_bytes",
        "public_key_sha256",
        "response_canonical_bytes",
        "response_sha256",
    ):
        left = getattr(candidate, field_name)
        right = getattr(expected, field_name)
        if type(left) is not type(right) or left != right:
            raise LoaderManifestImportError()


def _require_request(
    request: UnsignedLoaderManifestRequest,
    *,
    expected_request: UnsignedLoaderManifestRequest,
) -> _RequestContext:
    if type(request) is not UnsignedLoaderManifestRequest:
        raise LoaderManifestImportError()
    if type(expected_request) is not UnsignedLoaderManifestRequest:
        raise LoaderManifestImportError()
    if (
        type(request.external_signing_request_bytes) is not bytes
        or type(request.manifest_body_canonical_bytes) is not bytes
        or type(request.signature_payload_bytes) is not bytes
        or type(request.external_signing_request_sha256) is not str
        or type(request.manifest_body_sha256) is not str
        or type(request.signature_payload_sha256) is not str
        or type(request.generation) is not int
        or type(request.inventory_body_sha256) is not str
        or type(request.signed_inventory_response_sha256) is not str
        or type(expected_request.external_signing_request_bytes) is not bytes
        or type(expected_request.manifest_body_canonical_bytes) is not bytes
        or type(expected_request.signature_payload_bytes) is not bytes
        or type(expected_request.external_signing_request_sha256) is not str
        or type(expected_request.manifest_body_sha256) is not str
        or type(expected_request.signature_payload_sha256) is not str
        or type(expected_request.generation) is not int
        or type(expected_request.inventory_body_sha256) is not str
        or type(expected_request.signed_inventory_response_sha256) is not str
    ):
        raise LoaderManifestImportError()
    if (
        request.external_signing_request_bytes != expected_request.external_signing_request_bytes
        or request.external_signing_request_sha256
        != expected_request.external_signing_request_sha256
        or request.generation != expected_request.generation
        or request.inventory_body_sha256 != expected_request.inventory_body_sha256
        or request.manifest_body_canonical_bytes != expected_request.manifest_body_canonical_bytes
        or request.manifest_body_sha256 != expected_request.manifest_body_sha256
        or request.signature_payload_bytes != expected_request.signature_payload_bytes
        or request.signature_payload_sha256 != expected_request.signature_payload_sha256
        or request.signed_inventory_response_sha256
        != expected_request.signed_inventory_response_sha256
    ):
        raise LoaderManifestImportError()
    signing_request_sha256 = _sha256(request.external_signing_request_bytes)
    manifest_body_sha256 = _sha256(request.manifest_body_canonical_bytes)
    signature_payload_sha256 = _sha256(request.signature_payload_bytes)
    if (
        request.external_signing_request_sha256 != signing_request_sha256
        or request.manifest_body_sha256 != manifest_body_sha256
        or request.signature_payload_bytes
        != _signature_payload(
            domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
            body_canonical_bytes=request.manifest_body_canonical_bytes,
        )
        or request.signature_payload_sha256 != signature_payload_sha256
    ):
        raise LoaderManifestImportError()
    signing_request = _json_mapping_from_canonical_bytes(
        request.external_signing_request_bytes,
        max_bytes=MAX_LOADER_MANIFEST_REQUEST_BYTES,
    )
    manifest_body = _json_mapping_from_canonical_bytes(
        request.manifest_body_canonical_bytes,
        max_bytes=MAX_MANIFEST_BYTES,
    )
    _require_exact_keys(signing_request, _REQUEST_KEYS)
    inventory_public_key_sha256 = _require_digest(signing_request["inventory_public_key_sha256"])
    if (
        _require_generation(signing_request["generation"]) != request.generation
        or signing_request["inventory_body_sha256"] != request.inventory_body_sha256
        or not _is_digest(signing_request["inventory_external_signing_request_sha256"])
        or not _is_digest(signing_request["inventory_signature_response_sha256"])
        or signing_request["manifest_body_sha256"] != request.manifest_body_sha256
        or signing_request["non_established_claims"] != dict(NON_ESTABLISHED_CLAIMS)
        or signing_request["schema_version"] != LOADER_MANIFEST_SIGNING_REQUEST_SCHEMA_VERSION
        or signing_request["signature_domain"] != LOCAL_INFERENCE_MANIFEST_DOMAIN
        or signing_request["signature_payload_kind"] != "domain-nul-manifest-body"
        or signing_request["signature_payload_sha256"] != request.signature_payload_sha256
    ):
        raise LoaderManifestImportError()
    return _RequestContext(
        generation=request.generation,
        inventory_public_key_sha256=inventory_public_key_sha256,
        manifest_body=manifest_body,
        manifest_body_canonical_bytes=request.manifest_body_canonical_bytes,
        manifest_body_sha256=request.manifest_body_sha256,
        signing_request_bytes=request.external_signing_request_bytes,
        signing_request_sha256=request.external_signing_request_sha256,
        signature_payload_bytes=request.signature_payload_bytes,
        signature_payload_sha256=request.signature_payload_sha256,
    )


def _parse_response(response_bytes: bytes) -> dict[str, object]:
    response = _json_mapping_from_canonical_bytes(
        response_bytes,
        max_bytes=MAX_LOADER_MANIFEST_IMPORT_RESPONSE_BYTES,
    )
    _require_exact_keys(response, _RESPONSE_KEYS)
    return response


def _require_response_binds_request(
    *,
    response: dict[str, object],
    context: _RequestContext,
    public_key_sha256: str,
) -> None:
    if (
        response["schema_version"] != LOADER_MANIFEST_IMPORT_RESPONSE_SCHEMA_VERSION
        or response["algorithm"] != LOADER_MANIFEST_IMPORT_ALGORITHM
        or response["generation"] != context.generation
        or response["loader_manifest_signing_request_sha256"] != context.signing_request_sha256
        or response["manifest_body_sha256"] != context.manifest_body_sha256
        or response["manifest_signature_domain"] != LOCAL_INFERENCE_MANIFEST_DOMAIN
        or response["manifest_signature_payload_sha256"] != context.signature_payload_sha256
        or response["non_established_claims"] != dict(NON_ESTABLISHED_CLAIMS)
        or response["active_config_signature_domain"] != LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN
        or response["public_key_sha256"] != public_key_sha256
        or public_key_sha256 != context.inventory_public_key_sha256
    ):
        raise LoaderManifestImportError()
    for key in (
        "active_config_body_sha256",
        "active_config_envelope_sha256",
        "active_config_signature_payload_sha256",
        "loader_manifest_signing_request_sha256",
        "manifest_body_sha256",
        "manifest_envelope_sha256",
        "manifest_signature_payload_sha256",
        "public_key_sha256",
    ):
        _require_digest(response[key])
    _require_generation(response["generation"])


def _require_derived_response_digests(
    *,
    response: dict[str, object],
    active_body_bytes: bytes,
    active_envelope_bytes: bytes,
    manifest_envelope_bytes: bytes,
) -> None:
    active_signature_payload = _signature_payload(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body_canonical_bytes=active_body_bytes,
    )
    if (
        response["active_config_body_sha256"] != _sha256(active_body_bytes)
        or response["active_config_envelope_sha256"] != _sha256(active_envelope_bytes)
        or response["active_config_signature_payload_sha256"] != _sha256(active_signature_payload)
        or response["manifest_envelope_sha256"] != _sha256(manifest_envelope_bytes)
    ):
        raise LoaderManifestImportError()


def _require_imported_response(
    imported: ImportedLoaderManifestResponse,
) -> ImportedLoaderManifestResponse:
    if type(imported) is not ImportedLoaderManifestResponse:
        raise LoaderManifestImportError()
    for byte_value in (
        imported.active_config_body_canonical_bytes,
        imported.active_config_envelope_bytes,
        imported.loader_manifest_signing_request_bytes,
        imported.manifest_body_canonical_bytes,
        imported.manifest_envelope_bytes,
        imported.public_key_bytes,
        imported.response_canonical_bytes,
    ):
        if type(byte_value) is not bytes or not byte_value:
            raise LoaderManifestImportError()
    for digest_value in (
        imported.active_config_body_sha256,
        imported.active_config_envelope_sha256,
        imported.loader_manifest_signing_request_sha256,
        imported.manifest_body_sha256,
        imported.manifest_envelope_sha256,
        imported.public_key_sha256,
        imported.response_sha256,
    ):
        _require_digest(digest_value)
    if (
        type(imported.active_config_signature_b64) is not str
        or type(imported.manifest_signature_b64) is not str
        or type(imported.public_key_b64) is not str
        or type(imported.generation) is not int
        or imported.active_config_body_sha256
        != _sha256(imported.active_config_body_canonical_bytes)
        or imported.active_config_envelope_sha256 != _sha256(imported.active_config_envelope_bytes)
        or imported.loader_manifest_signing_request_sha256
        != _sha256(imported.loader_manifest_signing_request_bytes)
        or imported.manifest_body_sha256 != _sha256(imported.manifest_body_canonical_bytes)
        or imported.manifest_envelope_sha256 != _sha256(imported.manifest_envelope_bytes)
        or imported.public_key_sha256 != _sha256(imported.public_key_bytes)
        or imported.response_sha256 != _sha256(imported.response_canonical_bytes)
    ):
        raise LoaderManifestImportError()
    context = _request_context_from_imported(imported)
    response = _parse_response(imported.response_canonical_bytes)
    public_key_bytes = _decode_canonical_b64(
        response["public_key_b64"],
        expected_bytes=MAX_PUBLIC_KEY_BYTES,
    )
    manifest_signature = _decode_canonical_b64(
        response["manifest_signature_b64"],
        expected_bytes=64,
    )
    active_signature = _decode_canonical_b64(
        response["active_config_signature_b64"],
        expected_bytes=64,
    )
    _require_response_binds_request(
        response=response,
        context=context,
        public_key_sha256=_sha256(public_key_bytes),
    )
    _verify_signature(
        public_key_bytes=public_key_bytes,
        signature=manifest_signature,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body_canonical_bytes=imported.manifest_body_canonical_bytes,
    )
    manifest_envelope_bytes = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=context.manifest_body,
        signature_b64=_require_text(response["manifest_signature_b64"]),
    )
    active_body = _active_config_body(
        generation=context.generation,
        manifest_sha256=_sha256(manifest_envelope_bytes),
        trust_key_sha256=_sha256(public_key_bytes),
    )
    active_body_bytes = _canonical_json_bytes(active_body)
    _verify_signature(
        public_key_bytes=public_key_bytes,
        signature=active_signature,
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body_canonical_bytes=active_body_bytes,
    )
    active_envelope_bytes = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
        signature_b64=_require_text(response["active_config_signature_b64"]),
    )
    _require_derived_response_digests(
        response=response,
        active_body_bytes=active_body_bytes,
        active_envelope_bytes=active_envelope_bytes,
        manifest_envelope_bytes=manifest_envelope_bytes,
    )
    if (
        response["active_config_signature_b64"] != imported.active_config_signature_b64
        or response["manifest_signature_b64"] != imported.manifest_signature_b64
        or response["public_key_b64"] != imported.public_key_b64
        or public_key_bytes != imported.public_key_bytes
        or base64.b64encode(public_key_bytes).decode("ascii") != imported.public_key_b64
        or active_body_bytes != imported.active_config_body_canonical_bytes
        or active_envelope_bytes != imported.active_config_envelope_bytes
        or manifest_envelope_bytes != imported.manifest_envelope_bytes
    ):
        raise LoaderManifestImportError()
    return imported


def _request_context_from_imported(imported: ImportedLoaderManifestResponse) -> _RequestContext:
    signing_request = _json_mapping_from_canonical_bytes(
        imported.loader_manifest_signing_request_bytes,
        max_bytes=MAX_LOADER_MANIFEST_REQUEST_BYTES,
    )
    _require_exact_keys(signing_request, _REQUEST_KEYS)
    signature_payload_bytes = _signature_payload(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body_canonical_bytes=imported.manifest_body_canonical_bytes,
    )
    if (
        _require_generation(signing_request["generation"]) != imported.generation
        or signing_request["manifest_body_sha256"] != imported.manifest_body_sha256
        or signing_request["signature_payload_sha256"] != _sha256(signature_payload_bytes)
        or signing_request["non_established_claims"] != dict(NON_ESTABLISHED_CLAIMS)
        or signing_request["schema_version"] != LOADER_MANIFEST_SIGNING_REQUEST_SCHEMA_VERSION
        or signing_request["signature_domain"] != LOCAL_INFERENCE_MANIFEST_DOMAIN
        or signing_request["signature_payload_kind"] != "domain-nul-manifest-body"
    ):
        raise LoaderManifestImportError()
    return _RequestContext(
        generation=imported.generation,
        inventory_public_key_sha256=_require_digest(signing_request["inventory_public_key_sha256"]),
        manifest_body=_json_mapping_from_canonical_bytes(
            imported.manifest_body_canonical_bytes,
            max_bytes=MAX_MANIFEST_BYTES,
        ),
        manifest_body_canonical_bytes=imported.manifest_body_canonical_bytes,
        manifest_body_sha256=imported.manifest_body_sha256,
        signing_request_bytes=imported.loader_manifest_signing_request_bytes,
        signing_request_sha256=imported.loader_manifest_signing_request_sha256,
        signature_payload_bytes=signature_payload_bytes,
        signature_payload_sha256=_sha256(signature_payload_bytes),
    )


def _bundle_members(
    imported: ImportedLoaderManifestResponse,
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
) -> tuple[tuple[str, bytes], ...]:
    if type(artifact_payloads) is not tuple:
        raise LoaderManifestImportError()
    members: list[tuple[str, bytes]] = [
        (ACTIVE_CONFIG_RELATIVE_PATH, imported.active_config_envelope_bytes),
        (TRUST_KEY_RELATIVE_PATH, imported.public_key_bytes),
        (MANIFEST_RELATIVE_PATH, imported.manifest_envelope_bytes),
    ]
    expected_payloads = _expected_payloads(imported.to_manifest_body_mapping())
    if len(expected_payloads) != len(artifact_payloads):
        raise LoaderManifestImportError()
    total_model_bytes = 0
    seen: set[tuple[str, str, str]] = set()
    for expected, payload in zip(expected_payloads, artifact_payloads, strict=True):
        if type(payload) is not LoaderManifestArtifactPayload:
            raise LoaderManifestImportError()
        model_id, revision, filename, expected_sha256, expected_size = expected
        identity = (payload.model_id, payload.revision, payload.filename)
        if (
            identity in seen
            or identity != (model_id, revision, filename)
            or type(payload.payload) is not bytes
            or len(payload.payload) != expected_size
            or _sha256(payload.payload) != expected_sha256
        ):
            raise LoaderManifestImportError()
        seen.add(identity)
        total_model_bytes += len(payload.payload)
        if total_model_bytes > MAX_TOTAL_MODEL_BYTES:
            raise LoaderManifestImportError()
        relative_path = f"models/{model_id}/{revision}/{filename}"
        _require_model_relative_path(relative_path)
        members.append((relative_path, payload.payload))
    if len(members) > MAX_ZIP_ENTRIES:
        raise LoaderManifestImportError()
    paths = tuple(path for path, _data in members)
    if len(set(paths)) != len(paths):
        raise LoaderManifestImportError()
    return tuple(members)


def _expected_payloads(
    manifest_body: dict[str, object],
) -> tuple[tuple[str, str, str, str, int], ...]:
    _require_exact_keys(manifest_body, ("generation", "models", "runtime"))
    models = manifest_body["models"]
    if type(models) is not list:
        raise LoaderManifestImportError()
    expected: list[tuple[str, str, str, str, int]] = []
    for model in models:
        model_body = _require_mapping(model)
        _require_exact_keys(
            model_body,
            (
                "calibration_report_sha256",
                "files",
                "frame_bytes",
                "frame_label",
                "loaded_sha256",
                "method_name",
                "model_id",
                "purpose",
                "revision",
            ),
        )
        model_id = _require_text(model_body["model_id"])
        revision = _require_text(model_body["revision"])
        files = model_body["files"]
        if type(files) is not list:
            raise LoaderManifestImportError()
        for file_body_raw in files:
            file_body = _require_mapping(file_body_raw)
            _require_exact_keys(file_body, ("path", "sha256", "size"))
            filename = _require_text(file_body["path"])
            size = _require_model_file_size(file_body["size"])
            expected.append(
                (
                    model_id,
                    revision,
                    filename,
                    _require_digest(file_body["sha256"]),
                    size,
                )
            )
    return tuple(expected)


def _zip_stored_bytes(members: tuple[tuple[str, bytes], ...]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_STORED,
        allowZip64=False,
    ) as archive:
        archive.comment = b""
        for relative_path, data in members:
            info = zipfile.ZipInfo(filename=relative_path, date_time=FIXED_ZIP_DATE_TIME)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = ZIP_REGULAR_FILE_EXTERNAL_ATTR
            info.flag_bits = 0
            info.internal_attr = 0
            info.extra = b""
            info.comment = b""
            archive.writestr(info, data, compress_type=zipfile.ZIP_STORED)
    return bytes(buffer.getvalue())


def _new_imported_response(
    *,
    active_config_body_canonical_bytes: bytes,
    active_config_envelope_bytes: bytes,
    active_config_signature_b64: str,
    context: _RequestContext,
    manifest_envelope_bytes: bytes,
    manifest_signature_b64: str,
    public_key_b64: str,
    public_key_bytes: bytes,
    public_key_sha256: str,
    response_canonical_bytes: bytes,
) -> ImportedLoaderManifestResponse:
    imported = object.__new__(ImportedLoaderManifestResponse)
    object.__setattr__(
        imported,
        "active_config_body_canonical_bytes",
        active_config_body_canonical_bytes,
    )
    object.__setattr__(
        imported,
        "active_config_body_sha256",
        _sha256(active_config_body_canonical_bytes),
    )
    object.__setattr__(imported, "active_config_envelope_bytes", active_config_envelope_bytes)
    object.__setattr__(
        imported,
        "active_config_envelope_sha256",
        _sha256(active_config_envelope_bytes),
    )
    object.__setattr__(imported, "active_config_signature_b64", active_config_signature_b64)
    object.__setattr__(imported, "generation", context.generation)
    object.__setattr__(
        imported,
        "loader_manifest_signing_request_bytes",
        context.signing_request_bytes,
    )
    object.__setattr__(
        imported,
        "loader_manifest_signing_request_sha256",
        context.signing_request_sha256,
    )
    object.__setattr__(
        imported,
        "manifest_body_canonical_bytes",
        context.manifest_body_canonical_bytes,
    )
    object.__setattr__(imported, "manifest_body_sha256", context.manifest_body_sha256)
    object.__setattr__(imported, "manifest_envelope_bytes", manifest_envelope_bytes)
    object.__setattr__(imported, "manifest_envelope_sha256", _sha256(manifest_envelope_bytes))
    object.__setattr__(imported, "manifest_signature_b64", manifest_signature_b64)
    object.__setattr__(imported, "public_key_b64", public_key_b64)
    object.__setattr__(imported, "public_key_bytes", public_key_bytes)
    object.__setattr__(imported, "public_key_sha256", public_key_sha256)
    object.__setattr__(imported, "response_canonical_bytes", response_canonical_bytes)
    object.__setattr__(imported, "response_sha256", _sha256(response_canonical_bytes))
    return imported


def _new_assembled_bundle(
    *,
    bundle_bytes: bytes,
    generation: int,
    manifest_sha256: str,
    members: tuple[tuple[str, bytes], ...],
    trust_key_sha256: str,
) -> AssembledLocalInferenceBundle:
    assembled = object.__new__(AssembledLocalInferenceBundle)
    object.__setattr__(assembled, "bundle_bytes", bundle_bytes)
    object.__setattr__(assembled, "bundle_sha256", _sha256(bundle_bytes))
    object.__setattr__(assembled, "generation", generation)
    object.__setattr__(assembled, "manifest_sha256", manifest_sha256)
    object.__setattr__(
        assembled,
        "member_sha256s",
        MappingProxyType({path: _sha256(data) for path, data in members}),
    )
    object.__setattr__(
        assembled,
        "member_sizes",
        MappingProxyType({path: len(data) for path, data in members}),
    )
    object.__setattr__(assembled, "relative_paths", tuple(path for path, _data in members))
    object.__setattr__(assembled, "trust_key_sha256", trust_key_sha256)
    return assembled


def _active_config_body(
    *,
    generation: int,
    manifest_sha256: str,
    trust_key_sha256: str,
) -> dict[str, object]:
    return {
        "generation": generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": manifest_sha256,
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": trust_key_sha256,
    }


def _signed_envelope_bytes(
    *,
    domain: str,
    body: dict[str, object],
    signature_b64: str,
) -> bytes:
    return _canonical_json_bytes(
        {
            "body": body,
            "schema_version": domain,
            "signature_b64": signature_b64,
        }
    )


def _verify_signature(
    *,
    public_key_bytes: bytes,
    signature: bytes,
    domain: str,
    body_canonical_bytes: bytes,
) -> None:
    try:
        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(
            signature,
            _signature_payload(domain=domain, body_canonical_bytes=body_canonical_bytes),
        )
    except (InvalidSignature, TypeError, ValueError):
        raise LoaderManifestImportError() from None


def _signature_payload(*, domain: str, body_canonical_bytes: bytes) -> bytes:
    return domain.encode("ascii") + b"\0" + body_canonical_bytes


def _parse_canonical_json(raw: bytes, *, max_bytes: int) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise LoaderManifestImportError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LoaderManifestImportError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise LoaderManifestImportError()
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except LoaderManifestImportError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise LoaderManifestImportError() from None
    if _canonical_json_bytes(value) != raw:
        raise LoaderManifestImportError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        raise LoaderManifestImportError() from None


def _json_mapping_from_canonical_bytes(value: bytes, *, max_bytes: int) -> dict[str, object]:
    return _require_mapping(_parse_canonical_json(value, max_bytes=max_bytes))


def _require_mapping(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise LoaderManifestImportError()
    return cast(dict[str, object], value)


def _require_exact_keys(value: Mapping[str, object], expected: tuple[str, ...]) -> None:
    if set(value) != set(expected) or len(value) != len(expected):
        raise LoaderManifestImportError()


def _require_text(value: object) -> str:
    if type(value) is not str or not value:
        raise LoaderManifestImportError()
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise LoaderManifestImportError() from None
    return value


def _require_digest(value: object) -> str:
    text = _require_text(value)
    if _DIGEST.fullmatch(text) is None:
        raise LoaderManifestImportError()
    return text


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _require_generation(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise LoaderManifestImportError()
    return value


def _require_model_file_size(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_MODEL_FILE_BYTES:
        raise LoaderManifestImportError()
    return value


def _require_model_relative_path(value: object) -> str:
    text = _require_text(value)
    if _RELATIVE_MODEL_PATH.fullmatch(text) is None:
        raise LoaderManifestImportError()
    return text


def _decode_canonical_b64(value: object, *, expected_bytes: int) -> bytes:
    text = _require_text(value)
    try:
        decoded = base64.b64decode(text.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        raise LoaderManifestImportError() from None
    if len(decoded) != expected_bytes or base64.b64encode(decoded).decode("ascii") != text:
        raise LoaderManifestImportError()
    return decoded


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


__all__ = [
    "AssembledLocalInferenceBundle",
    "ImportedLoaderManifestResponse",
    "LoaderManifestImportError",
    "assemble_local_inference_bundle_bytes",
    "import_signed_loader_manifest_response",
]
