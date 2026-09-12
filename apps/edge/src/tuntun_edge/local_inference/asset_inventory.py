"""Unsigned canonical inventory construction for local-inference model assets."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal, cast

from tuntun_edge.local_inference.asset_schema import (
    CalibrationEvidenceArtifact,
    CalibrationEvidenceMetadata,
    ModelCardMetadata,
    OwnerPrivateProvenance,
)
from tuntun_edge.local_inference.bundle import (
    GOVERNED_ONNX_RUNTIME_FACTORY,
    GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    GOVERNED_ONNX_RUNTIME_MODULE,
    GOVERNED_ONNX_RUNTIME_NAME,
    GOVERNED_ONNX_RUNTIME_VERSION,
    MATERIALIZATION_CLAIMS,
    MAX_CALIBRATION_REPORT_BYTES,
    MAX_MODEL_FILE_BYTES,
    MAX_TOTAL_MODEL_BYTES,
)

ASSET_INVENTORY_SCHEMA_VERSION: Final = "tuntun.local-inference-asset-inventory.v1"
ASSET_INVENTORY_SIGNATURE_DOMAIN: Final = "tuntun.local-inference-asset-inventory-signing-input.v1"
ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION: Final = (
    "tuntun.local-inference-asset-inventory-signing-request.v1"
)
HELLO_TUNTUN_MODEL_ID: Final = "hello-tuntun-v1"
STOP_TUNTUN_MODEL_ID: Final = "stop-tuntun-v1"
LOCAL_VAD_MODEL_ID: Final = "vad-local-v1"
MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991
MAX_ARTIFACT_SIZE_BYTES: Final = MAX_MODEL_FILE_BYTES
MAX_ARTIFACTS_PER_MODEL: Final = 16

Purpose = Literal["wake", "stop", "vad"]

_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_REVISION: Final = re.compile(r"^[0-9a-f]{40,64}$")
_FILENAME: Final = re.compile(r"^[A-Za-z0-9_.-]+\.(?:onnx|json)$")
_MODEL_ORDER: Final = (HELLO_TUNTUN_MODEL_ID, STOP_TUNTUN_MODEL_ID, LOCAL_VAD_MODEL_ID)
_EXPECTED_MODELS: Final[frozenset[str]] = frozenset(_MODEL_ORDER)
_EXPECTED_PURPOSES: Final = MappingProxyType(
    {
        HELLO_TUNTUN_MODEL_ID: "wake",
        STOP_TUNTUN_MODEL_ID: "stop",
        LOCAL_VAD_MODEL_ID: "vad",
    }
)
_EXPECTED_ARTIFACT_ORDER: Final = MappingProxyType(
    {
        HELLO_TUNTUN_MODEL_ID: (
            "melspectrogram.onnx",
            "embedding_model.onnx",
            "model.onnx",
            "calibration-report.json",
        ),
        STOP_TUNTUN_MODEL_ID: (
            "melspectrogram.onnx",
            "embedding_model.onnx",
            "model.onnx",
            "calibration-report.json",
        ),
        LOCAL_VAD_MODEL_ID: ("model.onnx", "calibration-report.json"),
    }
)
_LICENSE_EVIDENCE_STATUS_BY_MODEL_CARD_LICENSE: Final = MappingProxyType(
    {
        "owner-private-unresolved": "owner_private_unresolved",
        "owner-private-accepted": "owner_private_accepted",
        "source-license-bound-in-provenance": "source_license_digest_bound",
    }
)


class AssetInventoryError(RuntimeError):
    """Content-free unsigned asset inventory rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-asset-inventory-rejected")


@dataclass(frozen=True, slots=True)
class AssetArtifactDescriptor:
    filename: str
    sha256: str
    size_bytes: int

    def __post_init__(self) -> None:
        _require_artifact_filename(self.filename)
        _require_digest(self.sha256)
        _require_artifact_size(self.size_bytes)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "filename": self.filename,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True, slots=True)
class ModelArtifactSet:
    model_id: str
    revision: str
    purpose: Purpose
    files: tuple[AssetArtifactDescriptor, ...]

    def __post_init__(self) -> None:
        _require_model_id(self.model_id)
        _require_revision(self.revision)
        _require_purpose(self.purpose)
        if type(self.files) is not tuple or not 1 <= len(self.files) <= MAX_ARTIFACTS_PER_MODEL:
            raise AssetInventoryError()
        for item in self.files:
            if type(item) is not AssetArtifactDescriptor:
                raise AssetInventoryError()


@dataclass(frozen=True, slots=True, init=False)
class UnsignedAssetInventory:
    canonical_bytes: bytes
    body_sha256: str
    external_signing_request_bytes: bytes
    external_signing_request_sha256: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise AssetInventoryError()

    @property
    def external_signing_request(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(self.external_signing_request_bytes)

    def to_json_mapping(self) -> dict[str, object]:
        return _json_mapping_from_canonical_bytes(self.canonical_bytes)


def build_unsigned_asset_inventory(
    *,
    artifact_sets: Sequence[ModelArtifactSet],
    calibrations: Sequence[CalibrationEvidenceMetadata],
    generation: object,
    model_cards: Sequence[ModelCardMetadata],
    provenances: Sequence[OwnerPrivateProvenance],
) -> UnsignedAssetInventory:
    try:
        return _build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=generation,
            model_cards=model_cards,
            provenances=provenances,
        )
    except AssetInventoryError:
        raise
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        raise AssetInventoryError() from None


def _build_unsigned_asset_inventory(
    *,
    artifact_sets: Sequence[ModelArtifactSet],
    calibrations: Sequence[CalibrationEvidenceMetadata],
    generation: object,
    model_cards: Sequence[ModelCardMetadata],
    provenances: Sequence[OwnerPrivateProvenance],
) -> UnsignedAssetInventory:
    generation_int = _require_generation(generation)
    cards_by_model = _index_model_cards(model_cards)
    provenances_by_model = _index_provenances(provenances)
    calibrations_by_model = _index_calibrations(calibrations)
    artifacts_by_model = _index_artifact_sets(artifact_sets)
    _require_total_artifact_size(artifacts_by_model)
    models = [
        _model_inventory_body(
            artifacts=artifacts_by_model[model_id],
            calibration=calibrations_by_model[model_id],
            model_card=cards_by_model[model_id],
            model_id=model_id,
            provenance=provenances_by_model[model_id],
        )
        for model_id in _MODEL_ORDER
    ]
    body: dict[str, object] = {
        "generation": generation_int,
        "materialization_claims": dict(sorted(MATERIALIZATION_CLAIMS.items())),
        "models": models,
        "runtime": {
            "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
            "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
            "inventory_sha256": GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
            "name": GOVERNED_ONNX_RUNTIME_NAME,
            "version": GOVERNED_ONNX_RUNTIME_VERSION,
        },
        "schema_version": ASSET_INVENTORY_SCHEMA_VERSION,
    }
    canonical_bytes = _canonical_json_bytes(body)
    body_sha256 = _sha256(canonical_bytes)
    signing_request: dict[str, object] = {
        "body_schema_version": ASSET_INVENTORY_SCHEMA_VERSION,
        "body_sha256": body_sha256,
        "generation": generation_int,
        "schema_version": ASSET_INVENTORY_SIGNING_REQUEST_SCHEMA_VERSION,
        "signature_domain": ASSET_INVENTORY_SIGNATURE_DOMAIN,
    }
    return _unsigned_inventory_from_validated_mappings(
        body=body,
        canonical_bytes=canonical_bytes,
        body_sha256=body_sha256,
        external_signing_request=signing_request,
    )


def _model_inventory_body(
    *,
    artifacts: ModelArtifactSet,
    calibration: CalibrationEvidenceMetadata,
    model_card: ModelCardMetadata,
    model_id: str,
    provenance: OwnerPrivateProvenance,
) -> dict[str, object]:
    expected_purpose = _EXPECTED_PURPOSES[model_id]
    expected_order = _EXPECTED_ARTIFACT_ORDER[model_id]
    if (
        artifacts.purpose != expected_purpose
        or artifacts.revision != model_card.revision
        or calibration.revision != model_card.revision
        or provenance.revision != model_card.revision
        or calibration.model_id != model_id
        or model_card.model_id != model_id
        or provenance.model_id != model_id
        or artifacts.model_id != model_id
    ):
        raise AssetInventoryError()
    _require_license_consistency(model_card=model_card, provenance=provenance)
    files_by_name = _artifact_files_by_name(artifacts.files)
    if set(files_by_name) != set(expected_order):
        raise AssetInventoryError()
    ordered_artifacts = tuple(files_by_name[name] for name in expected_order)
    calibration_report = files_by_name["calibration-report.json"]
    calibration_report_evidence = _calibration_report_evidence_artifact(calibration)
    if (
        calibration_report.size_bytes > MAX_CALIBRATION_REPORT_BYTES
        or calibration_report.sha256 != calibration.calibration_report_sha256
        or calibration_report_evidence.sha256 != calibration_report.sha256
        or calibration_report_evidence.size_bytes != calibration_report.size_bytes
    ):
        raise AssetInventoryError()
    return {
        "artifacts": [item.to_json_mapping() for item in ordered_artifacts],
        "calibration_report_sha256": calibration.calibration_report_sha256,
        "metadata_digests": {
            "calibration_evidence_sha256": _metadata_digest(calibration),
            "model_card_sha256": _metadata_digest(model_card),
            "provenance_sha256": _metadata_digest(provenance),
        },
        "model_id": model_id,
        "purpose": expected_purpose,
        "revision": model_card.revision,
        "runtime_profile_schema": calibration.runtime_profile_schema,
    }


def _unsigned_inventory_from_validated_mappings(
    *,
    body: dict[str, object],
    canonical_bytes: bytes,
    body_sha256: str,
    external_signing_request: dict[str, object],
) -> UnsignedAssetInventory:
    if body_sha256 != _sha256(canonical_bytes):
        raise AssetInventoryError()
    if _canonical_json_bytes(body) != canonical_bytes:
        raise AssetInventoryError()
    if external_signing_request.get("body_sha256") != body_sha256:
        raise AssetInventoryError()
    signing_request_bytes = _canonical_json_bytes(external_signing_request)
    inventory = object.__new__(UnsignedAssetInventory)
    object.__setattr__(inventory, "canonical_bytes", canonical_bytes)
    object.__setattr__(inventory, "body_sha256", body_sha256)
    object.__setattr__(inventory, "external_signing_request_bytes", signing_request_bytes)
    object.__setattr__(
        inventory,
        "external_signing_request_sha256",
        _sha256(signing_request_bytes),
    )
    return inventory


def _artifact_files_by_name(
    files: tuple[AssetArtifactDescriptor, ...],
) -> dict[str, AssetArtifactDescriptor]:
    by_name: dict[str, AssetArtifactDescriptor] = {}
    for item in files:
        if item.filename in by_name:
            raise AssetInventoryError()
        by_name[item.filename] = item
    return by_name


def _metadata_digest(
    metadata: ModelCardMetadata | OwnerPrivateProvenance | CalibrationEvidenceMetadata,
) -> str:
    return _sha256(_canonical_json_bytes(metadata.to_json_mapping()))


def _calibration_report_evidence_artifact(
    calibration: CalibrationEvidenceMetadata,
) -> CalibrationEvidenceArtifact:
    if (
        type(calibration.evidence_artifacts) is not tuple
        or len(calibration.evidence_artifacts) != 1
    ):
        raise AssetInventoryError()
    report = calibration.evidence_artifacts[0]
    if type(report) is not CalibrationEvidenceArtifact:
        raise AssetInventoryError()
    label = _require_text(report.label)
    _require_digest(report.sha256)
    _require_artifact_size(report.size_bytes)
    if label != "calibration-report":
        raise AssetInventoryError()
    if report.sha256 != calibration.calibration_report_sha256:
        raise AssetInventoryError()
    return report


def _require_license_consistency(
    *,
    model_card: ModelCardMetadata,
    provenance: OwnerPrivateProvenance,
) -> None:
    if (
        provenance.license_evidence.status
        != _LICENSE_EVIDENCE_STATUS_BY_MODEL_CARD_LICENSE[model_card.license]
    ):
        raise AssetInventoryError()


def _index_model_cards(values: Sequence[ModelCardMetadata]) -> dict[str, ModelCardMetadata]:
    by_model: dict[str, ModelCardMetadata] = {}
    for item in _require_sequence(values):
        if type(item) is not ModelCardMetadata or item.model_id in by_model:
            raise AssetInventoryError()
        by_model[item.model_id] = item
    _require_exact_model_keys(by_model)
    return by_model


def _index_provenances(
    values: Sequence[OwnerPrivateProvenance],
) -> dict[str, OwnerPrivateProvenance]:
    by_model: dict[str, OwnerPrivateProvenance] = {}
    for item in _require_sequence(values):
        if type(item) is not OwnerPrivateProvenance or item.model_id in by_model:
            raise AssetInventoryError()
        by_model[item.model_id] = item
    _require_exact_model_keys(by_model)
    return by_model


def _index_calibrations(
    values: Sequence[CalibrationEvidenceMetadata],
) -> dict[str, CalibrationEvidenceMetadata]:
    by_model: dict[str, CalibrationEvidenceMetadata] = {}
    for item in _require_sequence(values):
        if type(item) is not CalibrationEvidenceMetadata or item.model_id in by_model:
            raise AssetInventoryError()
        by_model[item.model_id] = item
    _require_exact_model_keys(by_model)
    return by_model


def _index_artifact_sets(values: Sequence[ModelArtifactSet]) -> dict[str, ModelArtifactSet]:
    by_model: dict[str, ModelArtifactSet] = {}
    for item in _require_sequence(values):
        if type(item) is not ModelArtifactSet or item.model_id in by_model:
            raise AssetInventoryError()
        by_model[item.model_id] = item
    _require_exact_model_keys(by_model)
    return by_model


def _require_total_artifact_size(artifact_sets: Mapping[str, ModelArtifactSet]) -> None:
    total = 0
    for model_id in _MODEL_ORDER:
        for item in artifact_sets[model_id].files:
            total += item.size_bytes
            if total > MAX_TOTAL_MODEL_BYTES:
                raise AssetInventoryError()


def _require_sequence(values: Sequence[object]) -> tuple[object, ...]:
    if type(values) not in {tuple, list}:
        raise AssetInventoryError()
    return tuple(values)


def _require_exact_model_keys(value: Mapping[str, object]) -> None:
    if set(value) != _EXPECTED_MODELS or len(value) != len(_EXPECTED_MODELS):
        raise AssetInventoryError()


def _require_generation(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise AssetInventoryError()
    return value


def _require_model_id(value: object) -> str:
    text = _require_text(value)
    if text not in _EXPECTED_MODELS:
        raise AssetInventoryError()
    return text


def _require_purpose(value: object) -> Purpose:
    text = _require_text(value)
    if text not in {"wake", "stop", "vad"}:
        raise AssetInventoryError()
    return cast(Purpose, text)


def _require_revision(value: object) -> str:
    text = _require_text(value)
    if _REVISION.fullmatch(text) is None:
        raise AssetInventoryError()
    return text


def _require_artifact_filename(value: object) -> str:
    text = _require_text(value)
    if _FILENAME.fullmatch(text) is None or "/" in text or "\\" in text or ":" in text:
        raise AssetInventoryError()
    return text


def _require_digest(value: object) -> str:
    text = _require_text(value)
    if _DIGEST.fullmatch(text) is None:
        raise AssetInventoryError()
    return text


def _require_artifact_size(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_ARTIFACT_SIZE_BYTES:
        raise AssetInventoryError()
    return value


def _require_text(value: object) -> str:
    if type(value) is not str or not value:
        raise AssetInventoryError()
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise AssetInventoryError() from None
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        raise AssetInventoryError() from None


def _json_mapping_from_canonical_bytes(value: bytes) -> dict[str, object]:
    if type(value) is not bytes or not value:
        raise AssetInventoryError()
    try:
        parsed = json.loads(value.decode("utf-8"))
    except (TypeError, ValueError, UnicodeDecodeError, RecursionError):
        raise AssetInventoryError() from None
    if type(parsed) is not dict:
        raise AssetInventoryError()
    return cast(dict[str, object], parsed)


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


__all__ = [
    "AssetArtifactDescriptor",
    "AssetInventoryError",
    "ModelArtifactSet",
    "UnsignedAssetInventory",
    "build_unsigned_asset_inventory",
]
