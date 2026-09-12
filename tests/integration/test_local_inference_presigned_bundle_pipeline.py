from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_edge.audio.vad import VAD_FRAME_BYTES
from tuntun_edge.audio.wakeword import HELLO_WAKE_MODEL_ID, STOP_KEYWORD_MODEL_ID, WAKE_FRAME_BYTES
from tuntun_edge.local_inference.asset_inventory import (
    ASSET_INVENTORY_SIGNATURE_DOMAIN,
    AssetArtifactDescriptor,
    ModelArtifactSet,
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
from tuntun_edge.local_inference.asset_signature_import import (
    build_asset_signature_response_bytes,
    import_signed_asset_inventory,
)
from tuntun_edge.local_inference.bundle import (
    LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    MANIFEST_RELATIVE_PATH,
    TRUST_KEY_RELATIVE_PATH,
    verify_local_inference_bundle,
)
from tuntun_edge.local_inference.loader_manifest_import import (
    assemble_local_inference_bundle_bytes,
    import_signed_loader_manifest_response,
)
from tuntun_edge.local_inference.loader_manifest_request import (
    NON_ESTABLISHED_CLAIMS,
    LoaderManifestArtifactPayload,
    build_loader_manifest_signing_request,
)
from tuntun_edge.local_inference.materializer import (
    stage_verified_local_inference_root,
    validate_materialized_local_inference_root,
)

REVISION = "a" * 64
QUALITY_SHA256 = "f" * 64
CORPUS_SHA256 = "1" * 64
THRESHOLD_SHA256 = "2" * 64
SOURCE_SHA256 = "3" * 64
CONVERSION_SHA256 = "4" * 64
RESPONSE_SCHEMA = "tuntun.local-inference-loader-manifest-import-response.v1"


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _public_key_bytes(private_key: Ed25519PrivateKey) -> bytes:
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def _openwakeword_calibration_bytes() -> bytes:
    return _canonical_json_bytes(
        {
            "classifier_model": {
                "feature_frames": 16,
                "input_name": "input",
                "output_index": 0,
                "path": "model.onnx",
                "positive_output_index": 0,
            },
            "embedding_model": {
                "embedding_dim": 96,
                "input_name": "input_1",
                "input_shape": [1, 76, 32, 1],
                "output_index": 0,
                "path": "embedding_model.onnx",
            },
            "initial_zero_prediction_frames": 5,
            "melspectrogram_model": {
                "input_name": "input",
                "mel_bins": 32,
                "mel_frames": 76,
                "mel_increment_frames": 8,
                "mel_transform_add": 2.0,
                "mel_transform_divide": 10.0,
                "output_index": 0,
                "path": "melspectrogram.onnx",
                "pcm_input_samples": 1760,
            },
            "method_name": "infer_score",
            "output_kind": "probability_float32",
            "pcm_frame_bytes": WAKE_FRAME_BYTES,
            "pcm_frame_samples": WAKE_FRAME_BYTES // 2,
            "raw_context_samples": 480,
            "sample_rate_hz": 16_000,
            "schema_version": "tuntun.openwakeword-onnx-pipeline.v1",
        }
    )


def _vad_calibration_bytes() -> bytes:
    return _canonical_json_bytes(
        {
            "context_samples": 64,
            "method_name": "infer_voice_score",
            "model": {
                "input_name": "input",
                "output_name": "output",
                "path": "model.onnx",
                "sample_rate_input_name": "sr",
                "state_input_name": "state",
                "state_output_name": "stateN",
            },
            "output_kind": "probability_float32",
            "pcm_window_bytes": VAD_FRAME_BYTES,
            "pcm_window_samples": VAD_FRAME_BYTES // 2,
            "sample_rate_hz": 16_000,
            "schema_version": "tuntun.silero-vad-onnx-stateful.v1",
            "state_shape": [2, 1, 128],
        }
    )


def _model_purpose(model_id: str) -> str:
    return {
        HELLO_WAKE_MODEL_ID: "wake",
        STOP_KEYWORD_MODEL_ID: "stop",
        "vad-local-v1": "vad",
    }[model_id]


def _intended_use(model_id: str) -> str:
    return {
        HELLO_WAKE_MODEL_ID: "local hello-tuntun wake-word detection only",
        STOP_KEYWORD_MODEL_ID: "local stop-tuntun interruption detection only",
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


def _calibration(model_id: str, calibration_bytes: bytes) -> CalibrationEvidenceMetadata:
    return CalibrationEvidenceMetadata(
        calibration_report_sha256=_sha256(calibration_bytes),
        environment_coverage=("quiet_home", "typical_home_noise"),
        evaluation_corpus_sha256=CORPUS_SHA256,
        evidence_artifacts=(
            CalibrationEvidenceArtifact(
                label="calibration-report",
                sha256=_sha256(calibration_bytes),
                size_bytes=len(calibration_bytes),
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


def _artifact(filename: str, payload: bytes) -> AssetArtifactDescriptor:
    return AssetArtifactDescriptor(
        filename=filename,
        sha256=_sha256(payload),
        size_bytes=len(payload),
    )


def _artifact_set(
    *,
    model_id: str,
    purpose: str,
    files: tuple[tuple[str, bytes], ...],
) -> ModelArtifactSet:
    return ModelArtifactSet(
        files=tuple(_artifact(filename, payload) for filename, payload in files),
        model_id=model_id,
        purpose=purpose,  # type: ignore[arg-type]
        revision=REVISION,
    )


def _payload(
    *,
    model_id: str,
    filename: str,
    payload: bytes,
) -> LoaderManifestArtifactPayload:
    return LoaderManifestArtifactPayload(
        filename=filename,
        model_id=model_id,
        payload=payload,
        revision=REVISION,
    )


def test_presigned_loader_manifest_response_assembles_verifies_stages_and_validates(
    tmp_path: Path,
) -> None:
    hello_cal = _openwakeword_calibration_bytes()
    stop_cal = _openwakeword_calibration_bytes()
    vad_cal = _vad_calibration_bytes()
    hello_files = (
        ("melspectrogram.onnx", b"governed-onnx-wake-melspectrogram-model"),
        ("embedding_model.onnx", b"governed-onnx-wake-embedding-model"),
        ("model.onnx", b"governed-onnx-wake-classifier-model"),
        ("calibration-report.json", hello_cal),
    )
    stop_files = (
        ("melspectrogram.onnx", b"governed-onnx-stop-melspectrogram-model"),
        ("embedding_model.onnx", b"governed-onnx-stop-embedding-model"),
        ("model.onnx", b"governed-onnx-stop-classifier-model"),
        ("calibration-report.json", stop_cal),
    )
    vad_files = (
        ("model.onnx", b"governed-onnx-silero-vad-model"),
        ("calibration-report.json", vad_cal),
    )
    inventory = build_unsigned_asset_inventory(
        artifact_sets=(
            _artifact_set(model_id=HELLO_WAKE_MODEL_ID, purpose="wake", files=hello_files),
            _artifact_set(model_id=STOP_KEYWORD_MODEL_ID, purpose="stop", files=stop_files),
            _artifact_set(model_id="vad-local-v1", purpose="vad", files=vad_files),
        ),
        calibrations=(
            _calibration(HELLO_WAKE_MODEL_ID, hello_cal),
            _calibration(STOP_KEYWORD_MODEL_ID, stop_cal),
            _calibration("vad-local-v1", vad_cal),
        ),
        generation=7,
        model_cards=(
            _model_card(HELLO_WAKE_MODEL_ID),
            _model_card(STOP_KEYWORD_MODEL_ID),
            _model_card("vad-local-v1"),
        ),
        provenances=(
            _provenance(HELLO_WAKE_MODEL_ID),
            _provenance(STOP_KEYWORD_MODEL_ID),
            _provenance("vad-local-v1"),
        ),
    )
    external_signer = Ed25519PrivateKey.generate()
    public_key = _public_key_bytes(external_signer)
    imported_asset_signature = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=_b64(public_key),
        signature_b64=_b64(
            external_signer.sign(
                ASSET_INVENTORY_SIGNATURE_DOMAIN.encode("ascii")
                + b"\0"
                + inventory.external_signing_request_bytes
            )
        ),
    )
    signed_inventory = import_signed_asset_inventory(
        inventory=inventory,
        response_bytes=imported_asset_signature,
    )
    artifact_payloads = tuple(
        _payload(model_id=model_id, filename=filename, payload=payload)
        for model_id, files in (
            (HELLO_WAKE_MODEL_ID, hello_files),
            (STOP_KEYWORD_MODEL_ID, stop_files),
            ("vad-local-v1", vad_files),
        )
        for filename, payload in files
    )
    loader_request = build_loader_manifest_signing_request(
        artifact_payloads=artifact_payloads,
        signed_inventory=signed_inventory,
    )
    manifest_signature_b64 = _b64(external_signer.sign(loader_request.signature_payload_bytes))
    manifest_envelope = _canonical_json_bytes(
        {
            "body": loader_request.to_manifest_body_mapping(),
            "schema_version": LOCAL_INFERENCE_MANIFEST_DOMAIN,
            "signature_b64": manifest_signature_b64,
        }
    )
    active_body = {
        "generation": loader_request.generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256(manifest_envelope),
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256(public_key),
    }
    active_body_bytes = _canonical_json_bytes(active_body)
    active_signature_payload = (
        LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN.encode("ascii") + b"\0" + active_body_bytes
    )
    active_signature_b64 = _b64(external_signer.sign(active_signature_payload))
    active_envelope = _canonical_json_bytes(
        {
            "body": active_body,
            "schema_version": LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
            "signature_b64": active_signature_b64,
        }
    )
    combined_response = _canonical_json_bytes(
        {
            "active_config_body_sha256": _sha256(active_body_bytes),
            "active_config_envelope_sha256": _sha256(active_envelope),
            "active_config_signature_b64": active_signature_b64,
            "active_config_signature_domain": LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
            "active_config_signature_payload_sha256": _sha256(active_signature_payload),
            "algorithm": "Ed25519",
            "generation": loader_request.generation,
            "loader_manifest_signing_request_sha256": (
                loader_request.external_signing_request_sha256
            ),
            "manifest_body_sha256": loader_request.manifest_body_sha256,
            "manifest_envelope_sha256": _sha256(manifest_envelope),
            "manifest_signature_b64": manifest_signature_b64,
            "manifest_signature_domain": LOCAL_INFERENCE_MANIFEST_DOMAIN,
            "manifest_signature_payload_sha256": loader_request.signature_payload_sha256,
            "non_established_claims": dict(NON_ESTABLISHED_CLAIMS),
            "public_key_b64": _b64(public_key),
            "public_key_sha256": _sha256(public_key),
            "schema_version": RESPONSE_SCHEMA,
        }
    )

    imported_loader_response = import_signed_loader_manifest_response(
        artifact_payloads=artifact_payloads,
        request=loader_request,
        response_bytes=combined_response,
        signed_inventory=signed_inventory,
    )
    assembled = assemble_local_inference_bundle_bytes(
        artifact_payloads=artifact_payloads,
        imported=imported_loader_response,
        request=loader_request,
        signed_inventory=signed_inventory,
    )
    bundle_path = tmp_path / "local-inference-bundle.zip"
    bundle_path.write_bytes(assembled.bundle_bytes)

    verified = verify_local_inference_bundle(
        bundle_path,
        expected_trust_key_sha256=assembled.trust_key_sha256,
    )
    stage_root = tmp_path / "stage"
    stage_verified_local_inference_root(verified, stage_root=stage_root)
    validate_materialized_local_inference_root(stage_root, expected=verified)

    assert verified.generation == 7
    assert verified.manifest_sha256 == assembled.manifest_sha256
    assert verified.trust_key_sha256 == assembled.trust_key_sha256
