"""Canonical loader-manifest signing request generation for governed assets."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID, WAKE_FRAME_BYTES
from tuntun_edge.local_inference.asset_inventory import (
    ASSET_INVENTORY_SCHEMA_VERSION,
    ASSET_INVENTORY_SIGNATURE_DOMAIN,
    ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION,
)
from tuntun_edge.local_inference.asset_signature_import import (
    ASSET_SIGNATURE_ALGORITHM,
    ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION,
    SignedAssetInventory,
)
from tuntun_edge.local_inference.asset_signature_import import (
    NON_ESTABLISHED_CLAIMS as INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS,
)
from tuntun_edge.local_inference.bundle import (
    CALIBRATION_REPORT_PATH,
    CONTROL_FLOW_ERRORS,
    GOVERNED_ONNX_RUNTIME_FACTORY,
    GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    GOVERNED_ONNX_RUNTIME_MODULE,
    GOVERNED_ONNX_RUNTIME_NAME,
    GOVERNED_ONNX_RUNTIME_VERSION,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    LOCAL_VAD_MODEL_ID,
    MATERIALIZATION_CLAIMS,
    MAX_CALIBRATION_REPORT_BYTES,
    MAX_MODEL_FILE_BYTES,
    MAX_TOTAL_MODEL_BYTES,
    OPENWAKEWORD_ONNX_PIPELINE_SCHEMA,
    SILERO_VAD_ONNX_STATEFUL_SCHEMA,
    ScoreMethodName,
    _validate_calibration_profile,
)

LOADER_MANIFEST_SIGNING_REQUEST_SCHEMA_VERSION: Final = (
    "tuntun.local-inference-loader-manifest-signing-request.v1"
)
MAX_LOADER_MANIFEST_REQUEST_BYTES: Final = 65_536
MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991

NON_ESTABLISHED_CLAIMS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "loader_manifest_signature": "not_imported",
        "loader_readiness": "not_established",
        "model_quality_claim": "not_made",
        "redistribution": "not_claimed",
        "runtime_loaded": "not_run",
    }
)

_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_FILENAME: Final = re.compile(r"^[A-Za-z0-9_.-]+\.(?:onnx|json)$")
_REVISION: Final = re.compile(r"^[0-9a-f]{40,64}$")
_MODEL_ORDER: Final = (HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID, LOCAL_VAD_MODEL_ID)
_EXPECTED_PURPOSES: Final = MappingProxyType(
    {
        HELLO_WAKE_MODEL_ID: "wake",
        STOP_KEYWORD_MODEL_ID: "stop",
        LOCAL_VAD_MODEL_ID: "vad",
    }
)
_EXPECTED_ARTIFACT_ORDER: Final = MappingProxyType(
    {
        HELLO_WAKE_MODEL_ID: (
            "melspectrogram.onnx",
            "embedding_model.onnx",
            "model.onnx",
            CALIBRATION_REPORT_PATH,
        ),
        STOP_KEYWORD_MODEL_ID: (
            "melspectrogram.onnx",
            "embedding_model.onnx",
            "model.onnx",
            CALIBRATION_REPORT_PATH,
        ),
        LOCAL_VAD_MODEL_ID: ("model.onnx", CALIBRATION_REPORT_PATH),
    }
)
_EXPECTED_RUNTIME_PROFILE_SCHEMA: Final = MappingProxyType(
    {
        HELLO_WAKE_MODEL_ID: OPENWAKEWORD_ONNX_PIPELINE_SCHEMA,
        STOP_KEYWORD_MODEL_ID: OPENWAKEWORD_ONNX_PIPELINE_SCHEMA,
        LOCAL_VAD_MODEL_ID: SILERO_VAD_ONNX_STATEFUL_SCHEMA,
    }
)
_EXPECTED_RUNTIME: Final[dict[str, object]] = {
    "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
    "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
    "inventory_sha256": GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    "name": GOVERNED_ONNX_RUNTIME_NAME,
    "version": GOVERNED_ONNX_RUNTIME_VERSION,
}
_EXPECTED_MATERIALIZATION_CLAIMS: Final[dict[str, object]] = dict(
    sorted(MATERIALIZATION_CLAIMS.items())
)
_MODEL_KEYS: Final = (
    "artifacts",
    "calibration_report_sha256",
    "metadata_digests",
    "model_id",
    "purpose",
    "revision",
    "runtime_profile_schema",
)
_METADATA_DIGEST_KEYS: Final = (
    "calibration_evidence_sha256",
    "model_card_sha256",
    "provenance_sha256",
)
_ARTIFACT_KEYS: Final = ("filename", "sha256", "size_bytes")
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
_INVENTORY_REQUEST_KEYS: Final = (
    "body_schema_version",
    "body_sha256",
    "generation",
    "schema_version",
    "signature_domain",
)

Purpose = Literal["wake", "stop", "vad"]


class LoaderManifestRequestError(RuntimeError):
    """Content-free loader-manifest signing request rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-loader-manifest-request-rejected")


@dataclass(frozen=True, slots=True)
class LoaderManifestArtifactPayload:
    model_id: str
    revision: str
    filename: str
    payload: bytes

    def __post_init__(self) -> None:
        _require_model_id(self.model_id)
        _require_revision(self.revision)
        _require_filename(self.filename)
        if type(self.payload) is not bytes or not self.payload:
            raise LoaderManifestRequestError()


@dataclass(frozen=True, slots=True, init=False)
class UnsignedLoaderManifestRequest:
    external_signing_request_bytes: bytes
    external_signing_request_sha256: str
    generation: int
    inventory_body_sha256: str
    manifest_body_canonical_bytes: bytes
    manifest_body_sha256: str
    signature_payload_bytes: bytes
    signature_payload_sha256: str
    signed_inventory_response_sha256: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise LoaderManifestRequestError()

    @property
    def external_signing_request(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(self.external_signing_request_bytes)

    def to_manifest_body_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(self.manifest_body_canonical_bytes)


def build_loader_manifest_signing_request(
    *,
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
    signed_inventory: SignedAssetInventory,
) -> UnsignedLoaderManifestRequest:
    try:
        signed_context = _require_signed_inventory(signed_inventory)
        manifest_body = _build_manifest_body(
            artifact_payloads=artifact_payloads,
            signed_context=signed_context,
        )
        manifest_bytes = _canonical_json_bytes(manifest_body)
        manifest_sha256 = _sha256(manifest_bytes)
        signature_payload_bytes = _manifest_signature_payload(manifest_bytes)
        signature_payload_sha256 = _sha256(signature_payload_bytes)
        external_request: dict[str, object] = {
            "generation": signed_context.generation,
            "inventory_body_sha256": signed_context.inventory_body_sha256,
            "inventory_external_signing_request_sha256": (
                signed_context.external_signing_request_sha256
            ),
            "inventory_public_key_sha256": signed_context.public_key_sha256,
            "inventory_signature_response_sha256": signed_context.response_sha256,
            "manifest_body_sha256": manifest_sha256,
            "non_established_claims": dict(NON_ESTABLISHED_CLAIMS),
            "schema_version": LOADER_MANIFEST_SIGNING_REQUEST_SCHEMA_VERSION,
            "signature_domain": LOCAL_INFERENCE_MANIFEST_DOMAIN,
            "signature_payload_kind": "domain-nul-manifest-body",
            "signature_payload_sha256": signature_payload_sha256,
        }
        external_request_bytes = _canonical_json_bytes(external_request)
        return _new_unsigned_loader_manifest_request(
            external_signing_request_bytes=external_request_bytes,
            generation=signed_context.generation,
            inventory_body_sha256=signed_context.inventory_body_sha256,
            manifest_body_canonical_bytes=manifest_bytes,
            manifest_body_sha256=manifest_sha256,
            signature_payload_bytes=signature_payload_bytes,
            signature_payload_sha256=signature_payload_sha256,
            signed_inventory_response_sha256=signed_context.response_sha256,
        )
    except CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        pass
    raise LoaderManifestRequestError()


@dataclass(frozen=True, slots=True)
class _SignedInventoryContext:
    external_signing_request_bytes: bytes
    external_signing_request_sha256: str
    generation: int
    inventory_body: dict[str, object]
    inventory_body_sha256: str
    public_key_sha256: str
    response_sha256: str


def _require_signed_inventory(signed_inventory: SignedAssetInventory) -> _SignedInventoryContext:
    if type(signed_inventory) is not SignedAssetInventory:
        raise LoaderManifestRequestError()
    if (
        type(signed_inventory.inventory_canonical_bytes) is not bytes
        or type(signed_inventory.external_signing_request_bytes) is not bytes
        or type(signed_inventory.response_canonical_bytes) is not bytes
        or signed_inventory.inventory_body_sha256
        != _sha256(signed_inventory.inventory_canonical_bytes)
        or signed_inventory.external_signing_request_sha256
        != _sha256(signed_inventory.external_signing_request_bytes)
        or signed_inventory.response_sha256 != _sha256(signed_inventory.response_canonical_bytes)
    ):
        raise LoaderManifestRequestError()
    inventory_body = _json_mapping_from_canonical_bytes(signed_inventory.inventory_canonical_bytes)
    inventory_request = _json_mapping_from_canonical_bytes(
        signed_inventory.external_signing_request_bytes
    )
    response = _json_mapping_from_canonical_bytes(signed_inventory.response_canonical_bytes)
    _require_exact_keys(inventory_request, _INVENTORY_REQUEST_KEYS)
    _require_exact_keys(response, _RESPONSE_KEYS)
    public_key_bytes = _decode_canonical_b64(response["public_key_b64"], expected_bytes=32)
    signature_bytes = _decode_canonical_b64(response["signature_b64"], expected_bytes=64)
    generation = _require_generation(inventory_request["generation"])
    if (
        inventory_request["body_sha256"] != signed_inventory.inventory_body_sha256
        or inventory_request["body_schema_version"] != ASSET_INVENTORY_SCHEMA_VERSION
        or inventory_request["schema_version"] != ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION
        or inventory_request["signature_domain"] != ASSET_INVENTORY_SIGNATURE_DOMAIN
        or response["algorithm"] != ASSET_SIGNATURE_ALGORITHM
        or response["external_signing_request_sha256"]
        != signed_inventory.external_signing_request_sha256
        or response["generation"] != generation
        or response["inventory_body_sha256"] != signed_inventory.inventory_body_sha256
        or response["non_established_claims"] != dict(INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS)
        or signed_inventory.non_established_claims
        != dict(INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS)
        or response["public_key_b64"] != signed_inventory.public_key_b64
        or response["public_key_sha256"] != _sha256(public_key_bytes)
        or response["public_key_sha256"] != signed_inventory.public_key_sha256
        or response["schema_version"] != ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION
        or response["signature_b64"] != signed_inventory.signature_b64
        or response["signature_domain"] != signed_inventory.signature_domain
        or response["signature_domain"] != ASSET_INVENTORY_SIGNATURE_DOMAIN
        or signed_inventory.signature_domain != ASSET_INVENTORY_SIGNATURE_DOMAIN
    ):
        raise LoaderManifestRequestError()
    _verify_inventory_signature(
        public_key_bytes=public_key_bytes,
        signature_bytes=signature_bytes,
        signing_request_bytes=signed_inventory.external_signing_request_bytes,
    )
    return _SignedInventoryContext(
        external_signing_request_bytes=signed_inventory.external_signing_request_bytes,
        external_signing_request_sha256=signed_inventory.external_signing_request_sha256,
        generation=generation,
        inventory_body=inventory_body,
        inventory_body_sha256=signed_inventory.inventory_body_sha256,
        public_key_sha256=signed_inventory.public_key_sha256,
        response_sha256=signed_inventory.response_sha256,
    )


def _build_manifest_body(
    *,
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
    signed_context: _SignedInventoryContext,
) -> dict[str, object]:
    payloads_by_identity = _index_payloads(artifact_payloads)
    models = _read_inventory_models(
        signed_context.inventory_body,
        generation=signed_context.generation,
    )
    model_entries: list[dict[str, object]] = []
    total_model_bytes = 0
    for model in models:
        entry, model_size = _manifest_model_entry(
            model=model,
            payloads_by_identity=payloads_by_identity,
        )
        total_model_bytes += model_size
        if total_model_bytes > MAX_TOTAL_MODEL_BYTES:
            raise LoaderManifestRequestError()
        model_entries.append(entry)
    expected_payloads = {
        (model["model_id"], model["revision"], artifact["filename"])
        for model in models
        for artifact in _read_artifacts(model)
    }
    if set(payloads_by_identity) != expected_payloads:
        raise LoaderManifestRequestError()
    return {
        "generation": signed_context.generation,
        "models": model_entries,
        "runtime": {
            "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
            "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
            "inventory_sha256": GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
            "name": GOVERNED_ONNX_RUNTIME_NAME,
            "runtime_download": False,
            "version": GOVERNED_ONNX_RUNTIME_VERSION,
        },
    }


def _manifest_model_entry(
    *,
    model: dict[str, object],
    payloads_by_identity: dict[tuple[str, str, str], LoaderManifestArtifactPayload],
) -> tuple[dict[str, object], int]:
    _require_exact_keys(model, _MODEL_KEYS)
    model_id = _require_model_id(model["model_id"])
    revision = _require_revision(model["revision"])
    purpose = _require_purpose(model["purpose"])
    method_name, frame_bytes, frame_label = _loader_contract_for_purpose(
        model_id=model_id,
        purpose=purpose,
    )
    artifacts = _read_artifacts(model)
    file_paths: set[str] = set()
    loaded_sha256 = hashlib.sha256()
    files: list[dict[str, object]] = []
    model_size = 0
    calibration_bytes: bytes | None = None
    calibration_sha256 = _require_digest(model["calibration_report_sha256"])
    for artifact in artifacts:
        filename = _require_filename(artifact["filename"])
        expected_sha256 = _require_digest(artifact["sha256"])
        expected_size = _require_file_size(artifact["size_bytes"])
        payload = payloads_by_identity.get((model_id, revision, filename))
        if payload is None or payload.payload is None:
            raise LoaderManifestRequestError()
        payload_bytes = payload.payload
        if (
            type(payload_bytes) is not bytes
            or len(payload_bytes) != expected_size
            or _sha256(payload_bytes) != expected_sha256
            or filename in file_paths
        ):
            raise LoaderManifestRequestError()
        if filename == CALIBRATION_REPORT_PATH:
            if expected_size > MAX_CALIBRATION_REPORT_BYTES:
                raise LoaderManifestRequestError()
            calibration_bytes = payload_bytes
        model_size += expected_size
        file_paths.add(filename)
        loaded_sha256.update(payload_bytes)
        files.append(
            {
                "path": filename,
                "sha256": expected_sha256,
                "size": expected_size,
            }
        )
    if calibration_bytes is None or _sha256(calibration_bytes) != calibration_sha256:
        raise LoaderManifestRequestError()
    _validate_calibration_profile(
        model_id=model_id,
        file_paths=frozenset(file_paths),
        calibration_bytes=calibration_bytes,
        method_name=method_name,
    )
    return (
        {
            "calibration_report_sha256": calibration_sha256,
            "files": files,
            "frame_bytes": frame_bytes,
            "frame_label": frame_label,
            "loaded_sha256": loaded_sha256.hexdigest(),
            "method_name": method_name,
            "model_id": model_id,
            "purpose": purpose,
            "revision": revision,
        },
        model_size,
    )


def _index_payloads(
    artifact_payloads: Sequence[LoaderManifestArtifactPayload],
) -> dict[tuple[str, str, str], LoaderManifestArtifactPayload]:
    if type(artifact_payloads) is not tuple:
        raise LoaderManifestRequestError()
    by_identity: dict[tuple[str, str, str], LoaderManifestArtifactPayload] = {}
    for item in artifact_payloads:
        if type(item) is not LoaderManifestArtifactPayload:
            raise LoaderManifestRequestError()
        identity = (item.model_id, item.revision, item.filename)
        if identity in by_identity:
            raise LoaderManifestRequestError()
        by_identity[identity] = item
    return by_identity


def _read_inventory_models(
    inventory_body: dict[str, object],
    *,
    generation: int,
) -> tuple[dict[str, object], ...]:
    _require_exact_keys(
        inventory_body,
        ("generation", "materialization_claims", "models", "runtime", "schema_version"),
    )
    if (
        _require_generation(inventory_body["generation"]) != generation
        or inventory_body["schema_version"] != ASSET_INVENTORY_SCHEMA_VERSION
        or inventory_body["materialization_claims"] != _EXPECTED_MATERIALIZATION_CLAIMS
    ):
        raise LoaderManifestRequestError()
    runtime = _require_mapping(inventory_body["runtime"])
    _require_exact_keys(
        runtime, ("factory", "import_module", "inventory_sha256", "name", "version")
    )
    if runtime != _EXPECTED_RUNTIME:
        raise LoaderManifestRequestError()
    models_raw = inventory_body["models"]
    if type(models_raw) is not list or len(models_raw) != 3:
        raise LoaderManifestRequestError()
    models = tuple(_require_mapping(item) for item in models_raw)
    for model in models:
        _validate_inventory_model(model)
    if tuple(_require_model_id(model["model_id"]) for model in models) != _MODEL_ORDER:
        raise LoaderManifestRequestError()
    return models


def _validate_inventory_model(model: dict[str, object]) -> None:
    _require_exact_keys(model, _MODEL_KEYS)
    model_id = _require_model_id(model["model_id"])
    if (
        _require_purpose(model["purpose"]) != _EXPECTED_PURPOSES[model_id]
        or _require_revision(model["revision"]) != model["revision"]
        or model["runtime_profile_schema"] != _EXPECTED_RUNTIME_PROFILE_SCHEMA[model_id]
    ):
        raise LoaderManifestRequestError()
    calibration_sha256 = _require_digest(model["calibration_report_sha256"])
    metadata_digests = _require_mapping(model["metadata_digests"])
    _require_exact_keys(metadata_digests, _METADATA_DIGEST_KEYS)
    for digest in metadata_digests.values():
        _require_digest(digest)
    artifacts = _read_artifacts(model)
    calibration_artifacts = [
        artifact
        for artifact in artifacts
        if _require_filename(artifact["filename"]) == CALIBRATION_REPORT_PATH
    ]
    if (
        len(calibration_artifacts) != 1
        or _require_digest(calibration_artifacts[0]["sha256"]) != calibration_sha256
        or _require_file_size(calibration_artifacts[0]["size_bytes"]) > MAX_CALIBRATION_REPORT_BYTES
    ):
        raise LoaderManifestRequestError()


def _read_artifacts(model: dict[str, object]) -> tuple[dict[str, object], ...]:
    _require_exact_keys(model, _MODEL_KEYS)
    model_id = _require_model_id(model["model_id"])
    artifacts = model["artifacts"]
    expected_order = _EXPECTED_ARTIFACT_ORDER[model_id]
    if type(artifacts) is not list or len(artifacts) != len(expected_order):
        raise LoaderManifestRequestError()
    artifact_mappings = tuple(_require_mapping(item) for item in artifacts)
    for artifact, expected_filename in zip(artifact_mappings, expected_order, strict=True):
        _require_exact_keys(artifact, _ARTIFACT_KEYS)
        if _require_filename(artifact["filename"]) != expected_filename:
            raise LoaderManifestRequestError()
        _require_digest(artifact["sha256"])
        _require_file_size(artifact["size_bytes"])
    return artifact_mappings


def _manifest_signature_payload(manifest_body_canonical_bytes: bytes) -> bytes:
    return LOCAL_INFERENCE_MANIFEST_DOMAIN.encode("ascii") + b"\0" + manifest_body_canonical_bytes


def _loader_contract_for_purpose(
    *,
    model_id: str,
    purpose: Purpose,
) -> tuple[ScoreMethodName, int, str]:
    if purpose == "wake" and model_id == HELLO_WAKE_MODEL_ID:
        return "infer_score", WAKE_FRAME_BYTES, "wake-frame-contract"
    if purpose == "stop" and model_id == STOP_KEYWORD_MODEL_ID:
        return "infer_score", WAKE_FRAME_BYTES, "stop-frame-contract"
    if purpose == "vad" and model_id == LOCAL_VAD_MODEL_ID:
        return "infer_voice_score", VAD_FRAME_BYTES, "vad-frame-contract"
    raise LoaderManifestRequestError()


def _new_unsigned_loader_manifest_request(
    *,
    external_signing_request_bytes: bytes,
    generation: int,
    inventory_body_sha256: str,
    manifest_body_canonical_bytes: bytes,
    manifest_body_sha256: str,
    signature_payload_bytes: bytes,
    signature_payload_sha256: str,
    signed_inventory_response_sha256: str,
) -> UnsignedLoaderManifestRequest:
    if (
        manifest_body_sha256 != _sha256(manifest_body_canonical_bytes)
        or signature_payload_bytes != _manifest_signature_payload(manifest_body_canonical_bytes)
        or signature_payload_sha256 != _sha256(signature_payload_bytes)
    ):
        raise LoaderManifestRequestError()
    request = object.__new__(UnsignedLoaderManifestRequest)
    object.__setattr__(request, "external_signing_request_bytes", external_signing_request_bytes)
    object.__setattr__(
        request,
        "external_signing_request_sha256",
        _sha256(external_signing_request_bytes),
    )
    object.__setattr__(request, "generation", generation)
    object.__setattr__(request, "inventory_body_sha256", inventory_body_sha256)
    object.__setattr__(request, "manifest_body_canonical_bytes", manifest_body_canonical_bytes)
    object.__setattr__(request, "manifest_body_sha256", manifest_body_sha256)
    object.__setattr__(request, "signature_payload_bytes", signature_payload_bytes)
    object.__setattr__(request, "signature_payload_sha256", signature_payload_sha256)
    object.__setattr__(
        request,
        "signed_inventory_response_sha256",
        signed_inventory_response_sha256,
    )
    return request


def _verify_inventory_signature(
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
        raise LoaderManifestRequestError() from None


def _parse_canonical_json(raw: bytes, *, max_bytes: int) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= max_bytes:
        raise LoaderManifestRequestError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LoaderManifestRequestError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise LoaderManifestRequestError()
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except LoaderManifestRequestError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise LoaderManifestRequestError() from None
    if _canonical_json_bytes(value) != raw:
        raise LoaderManifestRequestError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        raise LoaderManifestRequestError() from None


def _json_mapping_from_canonical_bytes(value: bytes) -> dict[str, object]:
    return _require_mapping(
        _parse_canonical_json(value, max_bytes=MAX_LOADER_MANIFEST_REQUEST_BYTES)
    )


def _require_mapping(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise LoaderManifestRequestError()
    return cast(dict[str, object], value)


def _require_exact_keys(value: Mapping[str, object], expected: tuple[str, ...]) -> None:
    if set(value) != set(expected) or len(value) != len(expected):
        raise LoaderManifestRequestError()


def _require_text(value: object) -> str:
    if type(value) is not str or not value:
        raise LoaderManifestRequestError()
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise LoaderManifestRequestError() from None
    return value


def _require_model_id(value: object) -> str:
    text = _require_text(value)
    if text not in _MODEL_ORDER:
        raise LoaderManifestRequestError()
    return text


def _require_revision(value: object) -> str:
    text = _require_text(value)
    if _REVISION.fullmatch(text) is None:
        raise LoaderManifestRequestError()
    return text


def _require_filename(value: object) -> str:
    text = _require_text(value)
    if _FILENAME.fullmatch(text) is None or "/" in text or "\\" in text or ":" in text:
        raise LoaderManifestRequestError()
    return text


def _require_purpose(value: object) -> Purpose:
    text = _require_text(value)
    if text not in {"wake", "stop", "vad"}:
        raise LoaderManifestRequestError()
    return cast(Purpose, text)


def _require_digest(value: object) -> str:
    text = _require_text(value)
    if _DIGEST.fullmatch(text) is None:
        raise LoaderManifestRequestError()
    return text


def _require_generation(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise LoaderManifestRequestError()
    return value


def _require_file_size(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_MODEL_FILE_BYTES:
        raise LoaderManifestRequestError()
    return value


def _decode_canonical_b64(value: object, *, expected_bytes: int) -> bytes:
    text = _require_text(value)
    try:
        decoded = base64.b64decode(text.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        raise LoaderManifestRequestError() from None
    if len(decoded) != expected_bytes or base64.b64encode(decoded).decode("ascii") != text:
        raise LoaderManifestRequestError()
    return decoded


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


__all__ = [
    "LoaderManifestArtifactPayload",
    "LoaderManifestRequestError",
    "UnsignedLoaderManifestRequest",
    "build_loader_manifest_signing_request",
]
