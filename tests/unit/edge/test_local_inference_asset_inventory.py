from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import FrozenInstanceError, fields, replace
from typing import Any, Literal, cast

import pytest
from tuntun_edge.local_inference.asset_inventory import (
    AssetArtifactDescriptor,
    AssetInventoryError,
    ModelArtifactSet,
    UnsignedAssetInventory,
    build_unsigned_asset_inventory,
)
from tuntun_edge.local_inference.asset_schema import (
    CalibrationEvidenceArtifact,
    CalibrationEvidenceMetadata,
    ConversionRecord,
    LicenseEvidence,
    ModelCardMetadata,
    OwnerPrivateProvenance,
    SourceArtifactHash,
)
from tuntun_edge.local_inference.bundle import (
    GOVERNED_ONNX_RUNTIME_FACTORY,
    GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    GOVERNED_ONNX_RUNTIME_MODULE,
    GOVERNED_ONNX_RUNTIME_NAME,
    GOVERNED_ONNX_RUNTIME_VERSION,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    MATERIALIZATION_CLAIMS,
    MAX_CALIBRATION_REPORT_BYTES,
    MAX_MODEL_FILE_BYTES,
    MAX_TOTAL_MODEL_BYTES,
)

REVISION = "a" * 64
MODEL_SHA256 = "b" * 64
MEL_SHA256 = "c" * 64
EMBED_SHA256 = "d" * 64
CALIBRATION_SHA256 = "e" * 64
QUALITY_SHA256 = "f" * 64
CORPUS_SHA256 = "1" * 64
THRESHOLD_SHA256 = "2" * 64
SOURCE_SHA256 = "3" * 64
CONVERSION_SHA256 = "4" * 64
OpenWakeWordPurpose = Literal["wake", "stop"]
ModelCardLicenseForTest = Literal[
    "owner-private-unresolved",
    "owner-private-accepted",
    "source-license-bound-in-provenance",
]


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _metadata_sha256(value: object) -> str:
    assert hasattr(value, "to_json_mapping")
    mapping = value.to_json_mapping()
    assert isinstance(mapping, dict)
    return _sha256(_canonical_json_bytes(mapping))


def _model_purpose(model_id: str) -> str:
    return {
        "hello-tuntun-v1": "wake",
        "stop-tuntun-v1": "stop",
        "vad-local-v1": "vad",
    }[model_id]


def _intended_use(model_id: str) -> str:
    return {
        "hello-tuntun-v1": "local hello-tuntun wake-word detection only",
        "stop-tuntun-v1": "local stop-tuntun interruption detection only",
        "vad-local-v1": "local voice activity gating only",
    }[model_id]


def _model_card(model_id: str) -> ModelCardMetadata:
    return ModelCardMetadata(
        consent_receipt_commitment_sha256="not_applicable",
        consent_receipt_generation=0,
        consent_receipt_purpose="not_applicable",
        intended_use=_intended_use(model_id),
        license="owner-private-unresolved",
        limitations=(
            "offline calibration evidence only",
            "not for identity or speaker recognition",
        ),
        model_id=model_id,  # type: ignore[arg-type]
        model_quality_claim="not_made",
        privacy_training_data="synthetic_or_public_only",
        redistribution="not_claimed",
        revision=REVISION,
        schema_version="tuntun.local-inference-model-card.v1",
    )


def _provenance(model_id: str) -> OwnerPrivateProvenance:
    return OwnerPrivateProvenance(
        conversion_records=(
            ConversionRecord(
                input_sha256=SOURCE_SHA256,
                output_sha256=CONVERSION_SHA256,
                tool_name="tuntun-local-poc-converter",
                tool_version="1.0.0",
            ),
        ),
        license_evidence=LicenseEvidence(
            license_evidence_sha256="not_applicable",
            spdx_id="NOASSERTION",
            status="owner_private_unresolved",
        ),
        model_id=model_id,  # type: ignore[arg-type]
        privacy_scope="owner_private",
        revision=REVISION,
        schema_version="tuntun.local-inference-owner-private-provenance.v1",
        source_artifacts=(
            SourceArtifactHash(
                label=f"{_model_purpose(model_id)}-source-artifact",
                sha256=SOURCE_SHA256,
                size_bytes=512,
            ),
        ),
    )


def _calibration(model_id: str) -> CalibrationEvidenceMetadata:
    return CalibrationEvidenceMetadata(
        calibration_report_sha256=CALIBRATION_SHA256,
        environment_coverage=("quiet_home", "typical_home_noise"),
        evaluation_corpus_sha256=CORPUS_SHA256,
        evidence_artifacts=(
            CalibrationEvidenceArtifact(
                label="calibration-report",
                sha256=CALIBRATION_SHA256,
                size_bytes=1024,
            ),
        ),
        false_wake_count=1,
        family_false_reject_count=5,
        family_target_utterance_count=100,
        model_id=model_id,  # type: ignore[arg-type]
        quality_evidence_schema="tuntun.local-inference-quality-evidence.v1",
        quality_evidence_sha256=QUALITY_SHA256,
        quality_state="accepted_for_owner_private_poc",
        representative_duration_hours=8,
        representative_utterance_count=100,
        revision=REVISION,
        runtime_profile_schema=(
            "tuntun.silero-vad-onnx-stateful.v1"
            if model_id == "vad-local-v1"
            else "tuntun.openwakeword-onnx-pipeline.v1"
        ),
        runtime_profile_validation="required_by_bundle_and_model_adapters",
        schema_version="tuntun.local-inference-calibration-evidence.v1",
        threshold_config_sha256=THRESHOLD_SHA256,
    )


def _unsafe_calibration_with_evidence_artifacts(
    model_id: str,
    evidence_artifacts: tuple[CalibrationEvidenceArtifact, ...],
) -> CalibrationEvidenceMetadata:
    original = _calibration(model_id)
    forged = object.__new__(CalibrationEvidenceMetadata)
    for item in fields(CalibrationEvidenceMetadata):
        object.__setattr__(forged, item.name, getattr(original, item.name))
    object.__setattr__(forged, "evidence_artifacts", evidence_artifacts)
    return forged


def _openwakeword_artifacts(model_id: str, purpose: OpenWakeWordPurpose) -> ModelArtifactSet:
    return ModelArtifactSet(
        files=(
            AssetArtifactDescriptor(
                filename="model.onnx",
                sha256=MODEL_SHA256,
                size_bytes=4096,
            ),
            AssetArtifactDescriptor(
                filename="calibration-report.json",
                sha256=CALIBRATION_SHA256,
                size_bytes=1024,
            ),
            AssetArtifactDescriptor(
                filename="embedding_model.onnx",
                sha256=EMBED_SHA256,
                size_bytes=3072,
            ),
            AssetArtifactDescriptor(
                filename="melspectrogram.onnx",
                sha256=MEL_SHA256,
                size_bytes=2048,
            ),
        ),
        model_id=model_id,
        purpose=purpose,
        revision=REVISION,
    )


def _vad_artifacts() -> ModelArtifactSet:
    return ModelArtifactSet(
        files=(
            AssetArtifactDescriptor(
                filename="calibration-report.json",
                sha256=CALIBRATION_SHA256,
                size_bytes=1024,
            ),
            AssetArtifactDescriptor(
                filename="model.onnx",
                sha256=MODEL_SHA256,
                size_bytes=4096,
            ),
        ),
        model_id="vad-local-v1",
        purpose="vad",
        revision=REVISION,
    )


def _all_metadata() -> tuple[
    tuple[ModelCardMetadata, ...],
    tuple[OwnerPrivateProvenance, ...],
    tuple[CalibrationEvidenceMetadata, ...],
    tuple[ModelArtifactSet, ...],
]:
    return (
        (
            _model_card("stop-tuntun-v1"),
            _model_card("vad-local-v1"),
            _model_card("hello-tuntun-v1"),
        ),
        (
            _provenance("vad-local-v1"),
            _provenance("hello-tuntun-v1"),
            _provenance("stop-tuntun-v1"),
        ),
        (
            _calibration("stop-tuntun-v1"),
            _calibration("hello-tuntun-v1"),
            _calibration("vad-local-v1"),
        ),
        (
            _vad_artifacts(),
            _openwakeword_artifacts("stop-tuntun-v1", "stop"),
            _openwakeword_artifacts("hello-tuntun-v1", "wake"),
        ),
    )


def _build_inventory() -> Any:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    return build_unsigned_asset_inventory(
        artifact_sets=artifact_sets,
        calibrations=calibrations,
        generation=7,
        model_cards=model_cards,
        provenances=provenances,
    )


def _canonical_body_from_inventory(inventory: Any) -> dict[str, object]:
    body = json.loads(inventory.canonical_bytes.decode("utf-8"))
    assert isinstance(body, dict)
    return body


def _canonical_signing_request_from_inventory(inventory: Any) -> dict[str, object]:
    signing_request = json.loads(inventory.external_signing_request_bytes.decode("utf-8"))
    assert isinstance(signing_request, dict)
    return signing_request


def _assert_no_signature_or_key_material(value: object) -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            assert str(key) not in {
                "key_id",
                "private_key",
                "public_key",
                "signature",
                "signature_b64",
                "signing_key",
            }
            assert "private" not in str(item)
            _assert_no_signature_or_key_material(item)
    elif isinstance(value, list):
        for item in value:
            _assert_no_signature_or_key_material(item)


def test_unsigned_inventory_binds_runtime_metadata_claims_and_ordered_artifacts() -> None:
    inventory = _build_inventory()

    body = inventory.to_json_mapping()
    assert inventory.canonical_bytes == _canonical_json_bytes(body)
    assert inventory.body_sha256 == _sha256(inventory.canonical_bytes)
    assert body["schema_version"] == "tuntun.local-inference-asset-inventory.v1"
    assert body["generation"] == 7
    assert body["runtime"] == {
        "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
        "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
        "inventory_sha256": GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
        "name": GOVERNED_ONNX_RUNTIME_NAME,
        "version": GOVERNED_ONNX_RUNTIME_VERSION,
    }
    assert body["materialization_claims"] == dict(sorted(MATERIALIZATION_CLAIMS.items()))

    models = body["models"]
    assert isinstance(models, list)
    assert [model["model_id"] for model in models] == [
        "hello-tuntun-v1",
        "stop-tuntun-v1",
        "vad-local-v1",
    ]
    assert [model["purpose"] for model in models] == ["wake", "stop", "vad"]
    assert [item["filename"] for item in models[0]["artifacts"]] == [
        "melspectrogram.onnx",
        "embedding_model.onnx",
        "model.onnx",
        "calibration-report.json",
    ]
    assert [item["filename"] for item in models[2]["artifacts"]] == [
        "model.onnx",
        "calibration-report.json",
    ]
    assert models[0]["metadata_digests"] == {
        "calibration_evidence_sha256": _metadata_sha256(_calibration("hello-tuntun-v1")),
        "model_card_sha256": _metadata_sha256(_model_card("hello-tuntun-v1")),
        "provenance_sha256": _metadata_sha256(_provenance("hello-tuntun-v1")),
    }
    assert models[0]["calibration_report_sha256"] == CALIBRATION_SHA256
    assert models[0]["runtime_profile_schema"] == "tuntun.openwakeword-onnx-pipeline.v1"
    assert models[2]["runtime_profile_schema"] == "tuntun.silero-vad-onnx-stateful.v1"

    signing_request = inventory.external_signing_request
    assert signing_request == {
        "body_schema_version": "tuntun.local-inference-asset-inventory.v1",
        "body_sha256": inventory.body_sha256,
        "generation": 7,
        "schema_version": "tuntun.local-inference-asset-inventory-signing-request.v1",
        "signature_domain": "tuntun.local-inference-asset-inventory-signing-input.v1",
    }
    assert inventory.external_signing_request_bytes == _canonical_json_bytes(signing_request)
    assert inventory.external_signing_request_sha256 == _sha256(
        inventory.external_signing_request_bytes
    )
    _assert_no_signature_or_key_material(body)
    _assert_no_signature_or_key_material(signing_request)
    with pytest.raises(FrozenInstanceError):
        inventory.body_sha256 = "0" * 64


def test_unsigned_inventory_constructor_is_factory_only() -> None:
    body = {"schema_version": "tuntun.local-inference-asset-inventory.v1"}
    canonical_bytes = _canonical_json_bytes(body)
    body_sha256 = _sha256(canonical_bytes)
    signing_request = {
        "body_schema_version": "tuntun.local-inference-asset-inventory.v1",
        "body_sha256": body_sha256,
        "generation": 7,
        "schema_version": "tuntun.local-inference-asset-inventory-signing-request.v1",
        "signature_domain": "tuntun.local-inference-asset-inventory-signing-input.v1",
    }
    signing_request_bytes = _canonical_json_bytes(signing_request)

    with pytest.raises(AssetInventoryError, match="local-inference-asset-inventory-rejected"):
        UnsignedAssetInventory(
            _body=body,
            _external_signing_request=signing_request,
            body_sha256=body_sha256,
            canonical_bytes=canonical_bytes,
            external_signing_request_bytes=signing_request_bytes,
            external_signing_request_sha256=_sha256(signing_request_bytes),
        )


def test_unsigned_inventory_projections_cannot_be_desynchronized_by_mutation() -> None:
    inventory = _build_inventory()
    canonical_body = _canonical_body_from_inventory(inventory)
    canonical_signing_request = _canonical_signing_request_from_inventory(inventory)

    projected_body = inventory.to_json_mapping()
    projected_body["generation"] = 8
    models = projected_body["models"]
    assert isinstance(models, list)
    first_model = models[0]
    assert isinstance(first_model, dict)
    artifacts = first_model["artifacts"]
    assert isinstance(artifacts, list)
    first_artifact = artifacts[0]
    assert isinstance(first_artifact, dict)
    first_artifact["size_bytes"] = 1
    projected_request = inventory.external_signing_request
    projected_request["body_sha256"] = "0" * 64

    private_body = getattr(inventory, "_body", None)
    if isinstance(private_body, dict):
        private_body["generation"] = 8
        private_models = private_body["models"]
        assert isinstance(private_models, list)
        private_first_model = private_models[0]
        assert isinstance(private_first_model, dict)
        private_artifacts = private_first_model["artifacts"]
        assert isinstance(private_artifacts, list)
        private_first_artifact = private_artifacts[0]
        assert isinstance(private_first_artifact, dict)
        private_first_artifact["size_bytes"] = 1

    private_request = getattr(inventory, "_external_signing_request", None)
    if isinstance(private_request, dict):
        private_request["body_sha256"] = "0" * 64

    assert inventory.to_json_mapping() == canonical_body
    assert inventory.external_signing_request == canonical_signing_request
    assert inventory.canonical_bytes == _canonical_json_bytes(canonical_body)
    assert inventory.body_sha256 == _sha256(inventory.canonical_bytes)
    assert inventory.external_signing_request_bytes == _canonical_json_bytes(
        canonical_signing_request
    )
    assert inventory.external_signing_request_sha256 == _sha256(
        inventory.external_signing_request_bytes
    )


def test_external_signing_request_is_not_loader_manifest_or_readiness_claim() -> None:
    inventory = _build_inventory()
    signing_request = inventory.external_signing_request

    assert signing_request["signature_domain"] != LOCAL_INFERENCE_MANIFEST_DOMAIN
    assert set(signing_request) == {
        "body_schema_version",
        "body_sha256",
        "generation",
        "schema_version",
        "signature_domain",
    }
    forbidden_loader_claims = {
        "files",
        "frame_bytes",
        "frame_label",
        "loaded_sha256",
        "method_name",
        "model_id",
        "ready",
        "readiness",
        "runtime_loaded",
    }
    assert forbidden_loader_claims.isdisjoint(signing_request)


def test_unsigned_inventory_is_deterministic_independent_of_input_ordering() -> None:
    first = _build_inventory()
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    second = build_unsigned_asset_inventory(
        artifact_sets=tuple(reversed(artifact_sets)),
        calibrations=tuple(reversed(calibrations)),
        generation=7,
        model_cards=tuple(reversed(model_cards)),
        provenances=tuple(reversed(provenances)),
    )

    assert second.canonical_bytes == first.canonical_bytes
    assert second.body_sha256 == first.body_sha256
    assert second.external_signing_request_bytes == first.external_signing_request_bytes


@pytest.mark.parametrize(
    "mutation",
    (
        "card_revision_mismatch",
        "provenance_model_mismatch",
        "calibration_revision_mismatch",
        "artifact_purpose_mismatch",
    ),
)
def test_unsigned_inventory_rejects_cross_document_model_revision_or_purpose_drift(
    mutation: str,
) -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    if mutation == "card_revision_mismatch":
        model_cards = (
            replace(_model_card("hello-tuntun-v1"), revision="c" * 64),
            _model_card("stop-tuntun-v1"),
            _model_card("vad-local-v1"),
        )
    elif mutation == "provenance_model_mismatch":
        provenances = (
            _provenance("hello-tuntun-v1"),
            _provenance("stop-tuntun-v1"),
            _provenance("stop-tuntun-v1"),
        )
    elif mutation == "calibration_revision_mismatch":
        calibrations = (
            replace(_calibration("hello-tuntun-v1"), revision="c" * 64),
            _calibration("stop-tuntun-v1"),
            _calibration("vad-local-v1"),
        )
    elif mutation == "artifact_purpose_mismatch":
        artifact_sets = (
            _openwakeword_artifacts("hello-tuntun-v1", "stop"),
            _openwakeword_artifacts("stop-tuntun-v1", "stop"),
            _vad_artifacts(),
        )

    with pytest.raises(AssetInventoryError, match="local-inference-asset-inventory-rejected"):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "missing_model",
        "duplicate_model",
        "extra_filename",
        "missing_filename",
        "duplicate_filename",
        "calibration_hash_mismatch",
    ),
)
def test_unsigned_inventory_rejects_non_exact_model_and_artifact_sets(mutation: str) -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    if mutation == "missing_model":
        artifact_sets = artifact_sets[:2]
    elif mutation == "duplicate_model":
        artifact_sets = (artifact_sets[0], artifact_sets[1], artifact_sets[1])
    elif mutation == "extra_filename":
        hello = _openwakeword_artifacts("hello-tuntun-v1", "wake")
        artifact_sets = (
            ModelArtifactSet(
                files=(
                    *hello.files,
                    AssetArtifactDescriptor(
                        filename="extra.onnx",
                        sha256="5" * 64,
                        size_bytes=1,
                    ),
                ),
                model_id="hello-tuntun-v1",
                purpose="wake",
                revision=REVISION,
            ),
            artifact_sets[1],
            artifact_sets[0],
        )
    elif mutation == "missing_filename":
        artifact_sets = (
            ModelArtifactSet(
                files=artifact_sets[2].files[:-1],
                model_id="hello-tuntun-v1",
                purpose="wake",
                revision=REVISION,
            ),
            artifact_sets[1],
            artifact_sets[0],
        )
    elif mutation == "duplicate_filename":
        hello = _openwakeword_artifacts("hello-tuntun-v1", "wake")
        artifact_sets = (
            ModelArtifactSet(
                files=(*hello.files, hello.files[0]),
                model_id="hello-tuntun-v1",
                purpose="wake",
                revision=REVISION,
            ),
            artifact_sets[1],
            artifact_sets[0],
        )
    elif mutation == "calibration_hash_mismatch":
        artifact_sets = (
            ModelArtifactSet(
                files=(
                    AssetArtifactDescriptor(
                        filename="melspectrogram.onnx",
                        sha256=MEL_SHA256,
                        size_bytes=2048,
                    ),
                    AssetArtifactDescriptor(
                        filename="embedding_model.onnx",
                        sha256=EMBED_SHA256,
                        size_bytes=3072,
                    ),
                    AssetArtifactDescriptor(
                        filename="model.onnx",
                        sha256=MODEL_SHA256,
                        size_bytes=4096,
                    ),
                    AssetArtifactDescriptor(
                        filename="calibration-report.json",
                        sha256="6" * 64,
                        size_bytes=1024,
                    ),
                ),
                model_id="hello-tuntun-v1",
                purpose="wake",
                revision=REVISION,
            ),
            artifact_sets[1],
            artifact_sets[0],
        )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


def test_unsigned_inventory_rejects_calibration_report_over_loader_cap() -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    artifact_sets = (
        ModelArtifactSet(
            files=(
                AssetArtifactDescriptor(
                    filename="melspectrogram.onnx",
                    sha256=MEL_SHA256,
                    size_bytes=2048,
                ),
                AssetArtifactDescriptor(
                    filename="embedding_model.onnx",
                    sha256=EMBED_SHA256,
                    size_bytes=3072,
                ),
                AssetArtifactDescriptor(
                    filename="model.onnx",
                    sha256=MODEL_SHA256,
                    size_bytes=4096,
                ),
                AssetArtifactDescriptor(
                    filename="calibration-report.json",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=MAX_CALIBRATION_REPORT_BYTES + 1,
                ),
            ),
            model_id="hello-tuntun-v1",
            purpose="wake",
            revision=REVISION,
        ),
        artifact_sets[1],
        artifact_sets[0],
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


def test_unsigned_inventory_rejects_calibration_evidence_size_mismatch() -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    calibrations = (
        replace(
            _calibration("hello-tuntun-v1"),
            evidence_artifacts=(
                CalibrationEvidenceArtifact(
                    label="calibration-report",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=1025,
                ),
            ),
        ),
        _calibration("stop-tuntun-v1"),
        _calibration("vad-local-v1"),
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


def test_unsigned_inventory_rejects_extra_calibration_evidence_artifact() -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    calibrations = (
        replace(
            _calibration("hello-tuntun-v1"),
            evidence_artifacts=(
                CalibrationEvidenceArtifact(
                    label="calibration-report",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=1024,
                ),
                CalibrationEvidenceArtifact(
                    label="quality-evidence",
                    sha256=QUALITY_SHA256,
                    size_bytes=256,
                ),
            ),
        ),
        _calibration("stop-tuntun-v1"),
        _calibration("vad-local-v1"),
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


@pytest.mark.parametrize(
    "evidence_artifacts",
    (
        (
            CalibrationEvidenceArtifact(
                label="quality-evidence",
                sha256=QUALITY_SHA256,
                size_bytes=256,
            ),
        ),
        (
            CalibrationEvidenceArtifact(
                label="calibration-report",
                sha256=CALIBRATION_SHA256,
                size_bytes=1024,
            ),
            CalibrationEvidenceArtifact(
                label="calibration-report",
                sha256=CALIBRATION_SHA256,
                size_bytes=1024,
            ),
        ),
        (
            CalibrationEvidenceArtifact(
                label="calibration-report",
                sha256="6" * 64,
                size_bytes=1024,
            ),
        ),
    ),
)
def test_unsigned_inventory_rejects_missing_duplicate_or_hash_mismatched_calibration_evidence(
    evidence_artifacts: tuple[CalibrationEvidenceArtifact, ...],
) -> None:
    model_cards, provenances, _calibrations, artifact_sets = _all_metadata()
    calibrations = (
        _unsafe_calibration_with_evidence_artifacts(
            "hello-tuntun-v1",
            evidence_artifacts,
        ),
        _calibration("stop-tuntun-v1"),
        _calibration("vad-local-v1"),
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("filename", "models/hello/model.onnx"),
        ("filename", "https://example.test/model.onnx"),
        ("filename", "child-voice.wav"),
        ("sha256", "B" * 64),
        ("sha256", "b" * 63),
        ("size_bytes", True),
        ("size_bytes", 0),
        ("size_bytes", MAX_MODEL_FILE_BYTES + 1),
    ),
)
def test_artifact_descriptor_rejects_paths_urls_identifiers_and_bad_bounds(
    field: str,
    value: object,
) -> None:
    kwargs: dict[str, object] = {
        "filename": "model.onnx",
        "sha256": MODEL_SHA256,
        "size_bytes": 4096,
    }
    kwargs[field] = value

    with pytest.raises(AssetInventoryError):
        cast_descriptor = cast(Any, AssetArtifactDescriptor)
        cast_descriptor(**kwargs)


def test_unsigned_inventory_rejects_aggregate_model_file_size_over_loader_cap() -> None:
    assert MAX_MODEL_FILE_BYTES * 10 > MAX_TOTAL_MODEL_BYTES
    model_cards, provenances, calibrations, _artifact_sets = _all_metadata()
    artifact_sets = (
        ModelArtifactSet(
            files=(
                AssetArtifactDescriptor(
                    filename="melspectrogram.onnx",
                    sha256=MEL_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="embedding_model.onnx",
                    sha256=EMBED_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="model.onnx",
                    sha256=MODEL_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="calibration-report.json",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
            ),
            model_id="hello-tuntun-v1",
            purpose="wake",
            revision=REVISION,
        ),
        ModelArtifactSet(
            files=(
                AssetArtifactDescriptor(
                    filename="melspectrogram.onnx",
                    sha256=MEL_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="embedding_model.onnx",
                    sha256=EMBED_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="model.onnx",
                    sha256=MODEL_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="calibration-report.json",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
            ),
            model_id="stop-tuntun-v1",
            purpose="stop",
            revision=REVISION,
        ),
        ModelArtifactSet(
            files=(
                AssetArtifactDescriptor(
                    filename="model.onnx",
                    sha256=MODEL_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
                AssetArtifactDescriptor(
                    filename="calibration-report.json",
                    sha256=CALIBRATION_SHA256,
                    size_bytes=MAX_MODEL_FILE_BYTES,
                ),
            ),
            model_id="vad-local-v1",
            purpose="vad",
            revision=REVISION,
        ),
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


def _source_license_evidence() -> LicenseEvidence:
    return LicenseEvidence(
        license_evidence_sha256="7" * 64,
        spdx_id="MIT",
        status="source_license_digest_bound",
    )


@pytest.mark.parametrize(
    ("card_license", "evidence"),
    (
        (
            "owner-private-unresolved",
            LicenseEvidence(
                license_evidence_sha256="not_applicable",
                spdx_id="NOASSERTION",
                status="owner_private_accepted",
            ),
        ),
        (
            "owner-private-accepted",
            LicenseEvidence(
                license_evidence_sha256="not_applicable",
                spdx_id="NOASSERTION",
                status="owner_private_unresolved",
            ),
        ),
        ("source-license-bound-in-provenance", _provenance("vad-local-v1").license_evidence),
        ("owner-private-unresolved", _source_license_evidence()),
    ),
)
def test_unsigned_inventory_rejects_license_claim_provenance_mismatch(
    card_license: ModelCardLicenseForTest,
    evidence: LicenseEvidence,
) -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    model_cards = (
        _model_card("hello-tuntun-v1"),
        _model_card("stop-tuntun-v1"),
        replace(_model_card("vad-local-v1"), license=card_license),
    )
    provenances = (
        _provenance("hello-tuntun-v1"),
        _provenance("stop-tuntun-v1"),
        replace(_provenance("vad-local-v1"), license_evidence=evidence),
    )

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=7,
            model_cards=model_cards,
            provenances=provenances,
        )


def test_unsigned_inventory_accepts_source_license_bound_vad_without_redistribution_claim() -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()
    model_cards = (
        _model_card("hello-tuntun-v1"),
        _model_card("stop-tuntun-v1"),
        replace(
            _model_card("vad-local-v1"),
            license="source-license-bound-in-provenance",
        ),
    )
    provenances = (
        _provenance("hello-tuntun-v1"),
        _provenance("stop-tuntun-v1"),
        replace(_provenance("vad-local-v1"), license_evidence=_source_license_evidence()),
    )

    inventory = build_unsigned_asset_inventory(
        artifact_sets=artifact_sets,
        calibrations=calibrations,
        generation=7,
        model_cards=model_cards,
        provenances=provenances,
    )

    assert inventory.to_json_mapping()["materialization_claims"] == dict(
        sorted(MATERIALIZATION_CLAIMS.items())
    )


@pytest.mark.parametrize("generation", (True, 0, -1, 9_007_199_254_740_992))
def test_unsigned_inventory_rejects_invalid_generation(generation: object) -> None:
    model_cards, provenances, calibrations, artifact_sets = _all_metadata()

    with pytest.raises(AssetInventoryError):
        build_unsigned_asset_inventory(
            artifact_sets=artifact_sets,
            calibrations=calibrations,
            generation=generation,
            model_cards=model_cards,
            provenances=provenances,
        )
