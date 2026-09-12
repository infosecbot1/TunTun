from __future__ import annotations

import asyncio
import base64
import hashlib
import inspect
import io
import json
import stat
import zipfile
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any

import pytest
import tuntun_edge.local_inference.loader_manifest_import as manifest_import_module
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
    SignedAssetInventory,
    build_asset_signature_response_bytes,
    import_signed_asset_inventory,
)
from tuntun_edge.local_inference.bundle import (
    ACTIVE_CONFIG_RELATIVE_PATH,
    LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    MANIFEST_RELATIVE_PATH,
    TRUST_KEY_RELATIVE_PATH,
    validate_signed_local_inference_root,
)
from tuntun_edge.local_inference.loader_manifest_import import (
    AssembledLocalInferenceBundle,
    ImportedLoaderManifestResponse,
    LoaderManifestImportError,
    assemble_local_inference_bundle_bytes,
    import_signed_loader_manifest_response,
)
from tuntun_edge.local_inference.loader_manifest_request import (
    NON_ESTABLISHED_CLAIMS,
    LoaderManifestArtifactPayload,
    build_loader_manifest_signing_request,
)

REVISION = "a" * 64
QUALITY_SHA256 = "f" * 64
CORPUS_SHA256 = "1" * 64
THRESHOLD_SHA256 = "2" * 64
SOURCE_SHA256 = "3" * 64
CONVERSION_SHA256 = "4" * 64
WAKE_MEL_BYTES = b"governed-onnx-wake-melspectrogram-model"
WAKE_EMBED_BYTES = b"governed-onnx-wake-embedding-model"
WAKE_MODEL_BYTES = b"governed-onnx-wake-classifier-model"
STOP_MEL_BYTES = b"governed-onnx-stop-melspectrogram-model"
STOP_EMBED_BYTES = b"governed-onnx-stop-embedding-model"
STOP_MODEL_BYTES = b"governed-onnx-stop-classifier-model"
VAD_MODEL_BYTES = b"governed-onnx-silero-vad-model"
RESPONSE_SCHEMA = "tuntun.local-inference-loader-manifest-import-response.v1"


class DictRootReader:
    def __init__(self, members: dict[str, bytes]) -> None:
        self._members = members

    def read_required_file(
        self,
        relative_path: str,
        *,
        max_bytes: int,
        exact_size: int | None = None,
    ) -> bytes:
        data = self._members[relative_path]
        if len(data) > max_bytes:
            raise AssertionError("test fixture exceeded max_bytes")
        if exact_size is not None and len(data) != exact_size:
            raise AssertionError("test fixture exact_size mismatch")
        return data

    def list_relative_paths(self) -> frozenset[str]:
        return frozenset(self._members)


class _HostileEquality:
    def __eq__(self, other: object) -> bool:
        raise RuntimeError("hostile equality must not leak")

    def __ne__(self, other: object) -> bool:
        raise RuntimeError("hostile equality must not leak")


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _public_key_bytes(private_key: Ed25519PrivateKey) -> bytes:
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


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


def _fixture() -> tuple[
    Any,
    SignedAssetInventory,
    tuple[LoaderManifestArtifactPayload, ...],
    Ed25519PrivateKey,
    bytes,
]:
    hello_cal = _openwakeword_calibration_bytes()
    stop_cal = _openwakeword_calibration_bytes()
    vad_cal = _vad_calibration_bytes()
    hello_files = (
        ("melspectrogram.onnx", WAKE_MEL_BYTES),
        ("embedding_model.onnx", WAKE_EMBED_BYTES),
        ("model.onnx", WAKE_MODEL_BYTES),
        ("calibration-report.json", hello_cal),
    )
    stop_files = (
        ("melspectrogram.onnx", STOP_MEL_BYTES),
        ("embedding_model.onnx", STOP_EMBED_BYTES),
        ("model.onnx", STOP_MODEL_BYTES),
        ("calibration-report.json", stop_cal),
    )
    vad_files = (
        ("model.onnx", VAD_MODEL_BYTES),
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
    private_key = Ed25519PrivateKey.generate()
    public_key_bytes = _public_key_bytes(private_key)
    inventory_signature = private_key.sign(
        ASSET_INVENTORY_SIGNATURE_DOMAIN.encode("ascii")
        + b"\0"
        + inventory.external_signing_request_bytes
    )
    inventory_response = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=_b64(public_key_bytes),
        signature_b64=_b64(inventory_signature),
    )
    signed_inventory = import_signed_asset_inventory(
        inventory=inventory,
        response_bytes=inventory_response,
    )
    payloads = tuple(
        _payload(model_id=model_id, filename=filename, payload=payload)
        for model_id, files in (
            (HELLO_WAKE_MODEL_ID, hello_files),
            (STOP_KEYWORD_MODEL_ID, stop_files),
            ("vad-local-v1", vad_files),
        )
        for filename, payload in files
    )
    request = build_loader_manifest_signing_request(
        artifact_payloads=payloads,
        signed_inventory=signed_inventory,
    )
    return request, signed_inventory, payloads, private_key, public_key_bytes


def _signed_envelope_bytes(*, domain: str, body: dict[str, object], signature_b64: str) -> bytes:
    return _canonical_json_bytes(
        {"body": body, "schema_version": domain, "signature_b64": signature_b64}
    )


def _combined_response_bytes(
    *,
    request: Any,
    private_key: Ed25519PrivateKey,
    public_key_bytes: bytes,
    updates: dict[str, object] | None = None,
) -> bytes:
    manifest_body = request.to_manifest_body_mapping()
    manifest_signature = private_key.sign(request.signature_payload_bytes)
    manifest_signature_b64 = _b64(manifest_signature)
    manifest_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=manifest_body,
        signature_b64=manifest_signature_b64,
    )
    active_body = {
        "generation": request.generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256(manifest_envelope),
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256(public_key_bytes),
    }
    active_body_bytes = _canonical_json_bytes(active_body)
    active_signature_payload = (
        LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN.encode("ascii") + b"\0" + active_body_bytes
    )
    active_signature_b64 = _b64(private_key.sign(active_signature_payload))
    active_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
        signature_b64=active_signature_b64,
    )
    response: dict[str, object] = {
        "active_config_body_sha256": _sha256(active_body_bytes),
        "active_config_envelope_sha256": _sha256(active_envelope),
        "active_config_signature_b64": active_signature_b64,
        "active_config_signature_domain": LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        "active_config_signature_payload_sha256": _sha256(active_signature_payload),
        "algorithm": "Ed25519",
        "generation": request.generation,
        "loader_manifest_signing_request_sha256": request.external_signing_request_sha256,
        "manifest_body_sha256": request.manifest_body_sha256,
        "manifest_envelope_sha256": _sha256(manifest_envelope),
        "manifest_signature_b64": manifest_signature_b64,
        "manifest_signature_domain": LOCAL_INFERENCE_MANIFEST_DOMAIN,
        "manifest_signature_payload_sha256": request.signature_payload_sha256,
        "non_established_claims": dict(NON_ESTABLISHED_CLAIMS),
        "public_key_b64": _b64(public_key_bytes),
        "public_key_sha256": _sha256(public_key_bytes),
        "schema_version": RESPONSE_SCHEMA,
    }
    if updates:
        response.update(updates)
    return _canonical_json_bytes(response)


def _import_response(
    *,
    artifact_payloads: tuple[LoaderManifestArtifactPayload, ...],
    request: Any,
    response_bytes: bytes,
    signed_inventory: SignedAssetInventory,
) -> ImportedLoaderManifestResponse:
    return import_signed_loader_manifest_response(
        artifact_payloads=artifact_payloads,
        request=request,
        response_bytes=response_bytes,
        signed_inventory=signed_inventory,
    )


def _imported_response() -> tuple[
    Any,
    SignedAssetInventory,
    tuple[LoaderManifestArtifactPayload, ...],
    ImportedLoaderManifestResponse,
]:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    response = _combined_response_bytes(
        request=request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )
    imported = _import_response(
        artifact_payloads=payloads,
        request=request,
        response_bytes=response,
        signed_inventory=signed_inventory,
    )
    return request, signed_inventory, payloads, imported


def _clone_request_with_manifest_body(request: Any, manifest_body: dict[str, object]) -> Any:
    manifest_bytes = _canonical_json_bytes(manifest_body)
    signature_payload = LOCAL_INFERENCE_MANIFEST_DOMAIN.encode("ascii") + b"\0" + manifest_bytes
    request_body = request.external_signing_request
    request_body["manifest_body_sha256"] = _sha256(manifest_bytes)
    request_body["signature_payload_sha256"] = _sha256(signature_payload)
    request_bytes = _canonical_json_bytes(request_body)
    forged = object.__new__(type(request))
    object.__setattr__(forged, "external_signing_request_bytes", request_bytes)
    object.__setattr__(forged, "external_signing_request_sha256", _sha256(request_bytes))
    object.__setattr__(forged, "generation", request.generation)
    object.__setattr__(forged, "inventory_body_sha256", request.inventory_body_sha256)
    object.__setattr__(forged, "manifest_body_canonical_bytes", manifest_bytes)
    object.__setattr__(forged, "manifest_body_sha256", _sha256(manifest_bytes))
    object.__setattr__(forged, "signature_payload_bytes", signature_payload)
    object.__setattr__(forged, "signature_payload_sha256", _sha256(signature_payload))
    object.__setattr__(
        forged,
        "signed_inventory_response_sha256",
        request.signed_inventory_response_sha256,
    )
    return forged


def _factory_bypassed_imported_with_bad_signatures(
    *,
    request: Any,
    public_key_bytes: bytes,
) -> ImportedLoaderManifestResponse:
    manifest_signature_b64 = _b64(b"x" * 64)
    manifest_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=request.to_manifest_body_mapping(),
        signature_b64=manifest_signature_b64,
    )
    active_body = {
        "generation": request.generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256(manifest_envelope),
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256(public_key_bytes),
    }
    active_body_bytes = _canonical_json_bytes(active_body)
    active_signature_payload = (
        LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN.encode("ascii") + b"\0" + active_body_bytes
    )
    active_signature_b64 = _b64(b"y" * 64)
    active_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
        signature_b64=active_signature_b64,
    )
    response = _canonical_json_bytes(
        {
            "active_config_body_sha256": _sha256(active_body_bytes),
            "active_config_envelope_sha256": _sha256(active_envelope),
            "active_config_signature_b64": active_signature_b64,
            "active_config_signature_domain": LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
            "active_config_signature_payload_sha256": _sha256(active_signature_payload),
            "algorithm": "Ed25519",
            "generation": request.generation,
            "loader_manifest_signing_request_sha256": request.external_signing_request_sha256,
            "manifest_body_sha256": request.manifest_body_sha256,
            "manifest_envelope_sha256": _sha256(manifest_envelope),
            "manifest_signature_b64": manifest_signature_b64,
            "manifest_signature_domain": LOCAL_INFERENCE_MANIFEST_DOMAIN,
            "manifest_signature_payload_sha256": request.signature_payload_sha256,
            "non_established_claims": dict(NON_ESTABLISHED_CLAIMS),
            "public_key_b64": _b64(public_key_bytes),
            "public_key_sha256": _sha256(public_key_bytes),
            "schema_version": RESPONSE_SCHEMA,
        }
    )
    forged = object.__new__(ImportedLoaderManifestResponse)
    for name, value in (
        ("active_config_body_canonical_bytes", active_body_bytes),
        ("active_config_body_sha256", _sha256(active_body_bytes)),
        ("active_config_envelope_bytes", active_envelope),
        ("active_config_envelope_sha256", _sha256(active_envelope)),
        ("active_config_signature_b64", active_signature_b64),
        ("generation", request.generation),
        ("loader_manifest_signing_request_bytes", request.external_signing_request_bytes),
        ("loader_manifest_signing_request_sha256", request.external_signing_request_sha256),
        ("manifest_body_canonical_bytes", request.manifest_body_canonical_bytes),
        ("manifest_body_sha256", request.manifest_body_sha256),
        ("manifest_envelope_bytes", manifest_envelope),
        ("manifest_envelope_sha256", _sha256(manifest_envelope)),
        ("manifest_signature_b64", manifest_signature_b64),
        ("public_key_b64", _b64(public_key_bytes)),
        ("public_key_bytes", public_key_bytes),
        ("public_key_sha256", _sha256(public_key_bytes)),
        ("response_canonical_bytes", response),
        ("response_sha256", _sha256(response)),
    ):
        object.__setattr__(forged, name, value)
    return forged


def _factory_bypassed_imported_from_response(
    *,
    public_key_bytes: bytes,
    request: Any,
    response: bytes,
) -> ImportedLoaderManifestResponse:
    response_body = _mapping_from_bytes(response)
    manifest_signature_b64 = response_body["manifest_signature_b64"]
    active_signature_b64 = response_body["active_config_signature_b64"]
    assert isinstance(manifest_signature_b64, str)
    assert isinstance(active_signature_b64, str)
    manifest_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=request.to_manifest_body_mapping(),
        signature_b64=manifest_signature_b64,
    )
    active_body = {
        "generation": request.generation,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256(manifest_envelope),
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256(public_key_bytes),
    }
    active_body_bytes = _canonical_json_bytes(active_body)
    active_envelope = _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
        signature_b64=active_signature_b64,
    )
    forged = object.__new__(ImportedLoaderManifestResponse)
    for name, value in (
        ("active_config_body_canonical_bytes", active_body_bytes),
        ("active_config_body_sha256", _sha256(active_body_bytes)),
        ("active_config_envelope_bytes", active_envelope),
        ("active_config_envelope_sha256", _sha256(active_envelope)),
        ("active_config_signature_b64", active_signature_b64),
        ("generation", request.generation),
        ("loader_manifest_signing_request_bytes", request.external_signing_request_bytes),
        ("loader_manifest_signing_request_sha256", request.external_signing_request_sha256),
        ("manifest_body_canonical_bytes", request.manifest_body_canonical_bytes),
        ("manifest_body_sha256", request.manifest_body_sha256),
        ("manifest_envelope_bytes", manifest_envelope),
        ("manifest_envelope_sha256", _sha256(manifest_envelope)),
        ("manifest_signature_b64", manifest_signature_b64),
        ("public_key_b64", _b64(public_key_bytes)),
        ("public_key_bytes", public_key_bytes),
        ("public_key_sha256", _sha256(public_key_bytes)),
        ("response_canonical_bytes", response),
        ("response_sha256", _sha256(response)),
    ):
        object.__setattr__(forged, name, value)
    return forged


def _mapping_from_bytes(value: bytes) -> dict[str, object]:
    parsed = json.loads(value.decode("utf-8"))
    assert isinstance(parsed, dict)
    return parsed


def _expected_zip_stored_bytes(members: tuple[tuple[str, bytes], ...]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_STORED,
        allowZip64=False,
    ) as archive:
        archive.comment = b""
        for relative_path, data in members:
            info = zipfile.ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o400) << 16
            info.flag_bits = 0
            info.internal_attr = 0
            info.extra = b""
            info.comment = b""
            archive.writestr(info, data, compress_type=zipfile.ZIP_STORED)
    return buffer.getvalue()


def _assert_content_free(exc: pytest.ExceptionInfo[LoaderManifestImportError]) -> None:
    assert str(exc.value) == "local-inference-loader-manifest-import-rejected"
    assert exc.value.__cause__ is None
    assert exc.value.__context__ is None


def test_import_signed_loader_manifest_response_derives_and_verifies_both_envelopes() -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    response = _combined_response_bytes(
        request=request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )

    imported = _import_response(
        artifact_payloads=payloads,
        request=request,
        response_bytes=response,
        signed_inventory=signed_inventory,
    )

    active_body = {
        "generation": 7,
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": imported.manifest_envelope_sha256,
        "trust_key_path": TRUST_KEY_RELATIVE_PATH,
        "trust_key_sha256": _sha256(public_key_bytes),
    }
    assert imported.to_manifest_body_mapping() == request.to_manifest_body_mapping()
    assert imported.to_active_config_body_mapping() == active_body
    assert imported.manifest_body_canonical_bytes == request.manifest_body_canonical_bytes
    assert imported.manifest_body_sha256 == request.manifest_body_sha256
    assert imported.loader_manifest_signing_request_bytes == request.external_signing_request_bytes
    assert imported.loader_manifest_signing_request_sha256 == (
        request.external_signing_request_sha256
    )
    assert imported.public_key_bytes == public_key_bytes
    assert imported.public_key_sha256 == _sha256(public_key_bytes)
    assert imported.response_canonical_bytes == response
    assert imported.response_sha256 == _sha256(response)
    assert imported.manifest_envelope_bytes == _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        body=request.to_manifest_body_mapping(),
        signature_b64=imported.manifest_signature_b64,
    )
    assert imported.manifest_envelope_sha256 == _sha256(imported.manifest_envelope_bytes)
    assert imported.active_config_envelope_bytes == _signed_envelope_bytes(
        domain=LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN,
        body=active_body,
        signature_b64=imported.active_config_signature_b64,
    )
    assert imported.active_config_envelope_sha256 == _sha256(imported.active_config_envelope_bytes)
    validate_signed_local_inference_root(
        DictRootReader(
            {
                ACTIVE_CONFIG_RELATIVE_PATH: imported.active_config_envelope_bytes,
                TRUST_KEY_RELATIVE_PATH: imported.public_key_bytes,
                MANIFEST_RELATIVE_PATH: imported.manifest_envelope_bytes,
                **{
                    f"models/{payload.model_id}/{payload.revision}/{payload.filename}": (
                        payload.payload
                    )
                    for payload in payloads
                },
            }
        )
    )


def test_import_rejects_replayed_or_mutated_response_bindings_content_free() -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    valid_response = _combined_response_bytes(
        request=request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )
    valid_mapping = _mapping_from_bytes(valid_response)

    for field, value in (
        ("schema_version", "wrong"),
        ("algorithm", "RSA"),
        ("generation", 8),
        ("loader_manifest_signing_request_sha256", "0" * 64),
        ("manifest_body_sha256", "1" * 64),
        ("manifest_signature_domain", LOCAL_INFERENCE_ACTIVE_CONFIG_DOMAIN),
        ("active_config_signature_domain", LOCAL_INFERENCE_MANIFEST_DOMAIN),
        ("public_key_sha256", "2" * 64),
        ("manifest_envelope_sha256", "3" * 64),
        ("active_config_envelope_sha256", "4" * 64),
        ("active_config_body_sha256", "5" * 64),
        ("manifest_signature_payload_sha256", "6" * 64),
        ("active_config_signature_payload_sha256", "7" * 64),
    ):
        mutated = dict(valid_mapping)
        mutated[field] = value
        with pytest.raises(LoaderManifestImportError) as exc:
            _import_response(
                artifact_payloads=payloads,
                request=request,
                response_bytes=_canonical_json_bytes(mutated),
                signed_inventory=signed_inventory,
            )
        _assert_content_free(exc)


def test_import_rebinds_task4_request_and_requires_not_imported_claim() -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    request_body = request.external_signing_request
    request_body["non_established_claims"] = {
        "loader_manifest_signature": "imported",
        "loader_readiness": "not_established",
        "model_quality_claim": "not_made",
        "redistribution": "not_claimed",
        "runtime_loaded": "not_run",
    }
    forged_request = object.__new__(type(request))
    for field in (
        "external_signing_request_bytes",
        "external_signing_request_sha256",
        "generation",
        "inventory_body_sha256",
        "manifest_body_canonical_bytes",
        "manifest_body_sha256",
        "signature_payload_bytes",
        "signature_payload_sha256",
        "signed_inventory_response_sha256",
    ):
        object.__setattr__(forged_request, field, getattr(request, field))
    request_bytes = _canonical_json_bytes(request_body)
    object.__setattr__(forged_request, "external_signing_request_bytes", request_bytes)
    object.__setattr__(forged_request, "external_signing_request_sha256", _sha256(request_bytes))
    response = _combined_response_bytes(
        request=forged_request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )

    with pytest.raises(LoaderManifestImportError) as exc:
        _import_response(
            artifact_payloads=payloads,
            request=forged_request,
            response_bytes=response,
            signed_inventory=signed_inventory,
        )

    _assert_content_free(exc)


@pytest.mark.parametrize("mutation", ("runtime", "model", "path", "claim"))
def test_import_rejects_self_signed_forged_task4_manifest_semantics(
    mutation: str,
) -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    body = request.to_manifest_body_mapping()
    if mutation == "runtime":
        runtime = body["runtime"]
        assert isinstance(runtime, dict)
        runtime["name"] = "attacker-runtime"
    elif mutation == "model":
        models = body["models"]
        assert isinstance(models, list)
        first_model = models[0]
        assert isinstance(first_model, dict)
        first_model["model_id"] = "vad-local-v1"
    elif mutation == "path":
        models = body["models"]
        assert isinstance(models, list)
        first_model = models[0]
        assert isinstance(first_model, dict)
        files = first_model["files"]
        assert isinstance(files, list)
        first_file = files[0]
        assert isinstance(first_file, dict)
        first_file["path"] = "weights.txt"
    else:
        runtime = body["runtime"]
        assert isinstance(runtime, dict)
        runtime["runtime_download"] = True
    forged_request = _clone_request_with_manifest_body(request, body)
    response = _combined_response_bytes(
        request=forged_request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )

    with pytest.raises(LoaderManifestImportError) as exc:
        _import_response(
            artifact_payloads=payloads,
            request=forged_request,
            response_bytes=response,
            signed_inventory=signed_inventory,
        )

    _assert_content_free(exc)


def test_import_rejects_duplicate_keys_noncanonical_base64_and_bad_signatures() -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    valid_response = _combined_response_bytes(
        request=request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )
    valid_mapping = _mapping_from_bytes(valid_response)
    duplicate = valid_response[:-1] + b',"schema_version":"x"}'
    no_padding = dict(valid_mapping)
    no_padding["manifest_signature_b64"] = str(no_padding["manifest_signature_b64"]).rstrip("=")
    bad_signature = dict(valid_mapping)
    bad_signature["active_config_signature_b64"] = _b64(b"x" * 64)

    for response in (
        duplicate,
        _canonical_json_bytes(no_padding),
        _canonical_json_bytes(bad_signature),
    ):
        with pytest.raises(LoaderManifestImportError) as exc:
            _import_response(
                artifact_payloads=payloads,
                request=request,
                response_bytes=response,
                signed_inventory=signed_inventory,
            )
        _assert_content_free(exc)


def test_imported_output_is_factory_only_immutable_and_revalidates_hostile_slots() -> None:
    request, signed_inventory, payloads, imported = _imported_response()

    with pytest.raises(LoaderManifestImportError):
        ImportedLoaderManifestResponse(
            active_config_body_canonical_bytes=imported.active_config_body_canonical_bytes,
            active_config_body_sha256=imported.active_config_body_sha256,
            active_config_envelope_bytes=imported.active_config_envelope_bytes,
            active_config_envelope_sha256=imported.active_config_envelope_sha256,
            active_config_signature_b64=imported.active_config_signature_b64,
            generation=7,
            loader_manifest_signing_request_bytes=request.external_signing_request_bytes,
            loader_manifest_signing_request_sha256=request.external_signing_request_sha256,
            manifest_body_canonical_bytes=request.manifest_body_canonical_bytes,
            manifest_body_sha256=request.manifest_body_sha256,
            manifest_envelope_bytes=imported.manifest_envelope_bytes,
            manifest_envelope_sha256=imported.manifest_envelope_sha256,
            manifest_signature_b64=imported.manifest_signature_b64,
            public_key_b64=imported.public_key_b64,
            public_key_bytes=imported.public_key_bytes,
            public_key_sha256=imported.public_key_sha256,
            response_canonical_bytes=imported.response_canonical_bytes,
            response_sha256=imported.response_sha256,
        )
    with pytest.raises(FrozenInstanceError):
        imported.generation = 8  # type: ignore[misc]
    projected = imported.to_active_config_body_mapping()
    projected["generation"] = 8
    assert imported.to_active_config_body_mapping()["generation"] == 7

    forged = object.__new__(ImportedLoaderManifestResponse)
    for field in (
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
        object.__setattr__(forged, field, getattr(imported, field))
    object.__setattr__(forged, "manifest_body_sha256", _HostileEquality())

    with pytest.raises(LoaderManifestImportError) as exc:
        assemble_local_inference_bundle_bytes(
            artifact_payloads=payloads,
            imported=forged,
            request=request,
            signed_inventory=signed_inventory,
        )
    _assert_content_free(exc)


@pytest.mark.parametrize(
    "mutation",
    ("missing", "extra", "duplicate", "wrong_bytes", "wrong_order", "list_container"),
)
def test_assembly_requires_exact_immutable_artifact_payload_sequence(mutation: str) -> None:
    request, signed_inventory, payloads, imported = _imported_response()
    if mutation == "missing":
        bad_payloads: Any = payloads[:-1]
    elif mutation == "extra":
        bad_payloads = (
            *payloads,
            LoaderManifestArtifactPayload(
                filename="extra.onnx",
                model_id=HELLO_WAKE_MODEL_ID,
                payload=b"extra",
                revision=REVISION,
            ),
        )
    elif mutation == "duplicate":
        bad_payloads = (*payloads, payloads[0])
    elif mutation == "wrong_bytes":
        bad_payloads = (
            LoaderManifestArtifactPayload(
                filename=payloads[0].filename,
                model_id=payloads[0].model_id,
                payload=payloads[0].payload + b"x",
                revision=payloads[0].revision,
            ),
            *payloads[1:],
        )
    elif mutation == "wrong_order":
        bad_payloads = (payloads[1], payloads[0], *payloads[2:])
    else:
        bad_payloads = list(payloads)

    with pytest.raises(LoaderManifestImportError) as exc:
        assemble_local_inference_bundle_bytes(
            artifact_payloads=bad_payloads,
            imported=imported,
            request=request,
            signed_inventory=signed_inventory,
        )

    _assert_content_free(exc)


def test_assembly_rejects_factory_bypassed_imported_response_with_bad_signatures() -> None:
    request, signed_inventory, payloads, _private_key, public_key_bytes = _fixture()
    forged = _factory_bypassed_imported_with_bad_signatures(
        request=request,
        public_key_bytes=public_key_bytes,
    )

    with pytest.raises(LoaderManifestImportError) as exc:
        assemble_local_inference_bundle_bytes(
            artifact_payloads=payloads,
            imported=forged,
            request=request,
            signed_inventory=signed_inventory,
        )

    _assert_content_free(exc)


def test_assembly_rejects_factory_bypassed_coherent_malicious_imported_response() -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    body = request.to_manifest_body_mapping()
    runtime = body["runtime"]
    assert isinstance(runtime, dict)
    runtime["name"] = "attacker-runtime"
    forged_request = _clone_request_with_manifest_body(request, body)
    response = _combined_response_bytes(
        request=forged_request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )
    forged = _factory_bypassed_imported_from_response(
        public_key_bytes=public_key_bytes,
        request=forged_request,
        response=response,
    )

    with pytest.raises(LoaderManifestImportError) as exc:
        assemble_local_inference_bundle_bytes(
            artifact_payloads=payloads,
            imported=forged,
            request=request,
            signed_inventory=signed_inventory,
        )

    _assert_content_free(exc)


def test_assemble_bundle_bytes_is_deterministic_stored_and_verifier_accepted(
    tmp_path: Path,
) -> None:
    request, signed_inventory, payloads, imported = _imported_response()

    assembled = assemble_local_inference_bundle_bytes(
        artifact_payloads=payloads,
        imported=imported,
        request=request,
        signed_inventory=signed_inventory,
    )
    rebuilt = assemble_local_inference_bundle_bytes(
        artifact_payloads=payloads,
        imported=imported,
        request=request,
        signed_inventory=signed_inventory,
    )

    assert assembled.bundle_bytes == rebuilt.bundle_bytes
    assert assembled.bundle_sha256 == _sha256(assembled.bundle_bytes)
    assert assembled.manifest_sha256 == imported.manifest_envelope_sha256
    assert assembled.trust_key_sha256 == imported.public_key_sha256
    assert assembled.member_sha256s[ACTIVE_CONFIG_RELATIVE_PATH] == (
        imported.active_config_envelope_sha256
    )
    assert assembled.member_sizes[TRUST_KEY_RELATIVE_PATH] == 32
    expected_members = (
        (ACTIVE_CONFIG_RELATIVE_PATH, imported.active_config_envelope_bytes),
        (TRUST_KEY_RELATIVE_PATH, imported.public_key_bytes),
        (MANIFEST_RELATIVE_PATH, imported.manifest_envelope_bytes),
        *(
            (f"models/{payload.model_id}/{payload.revision}/{payload.filename}", payload.payload)
            for payload in payloads
        ),
    )
    assert assembled.bundle_bytes == _expected_zip_stored_bytes(expected_members)
    with pytest.raises(FrozenInstanceError):
        assembled.bundle_sha256 = "0" * 64  # type: ignore[misc]
    with pytest.raises(TypeError):
        assembled.member_sizes[TRUST_KEY_RELATIVE_PATH] = 31  # type: ignore[index]
    with pytest.raises(LoaderManifestImportError):
        AssembledLocalInferenceBundle(
            bundle_bytes=assembled.bundle_bytes,
            bundle_sha256=assembled.bundle_sha256,
            generation=7,
            manifest_sha256=assembled.manifest_sha256,
            member_sha256s=assembled.member_sha256s,
            member_sizes=assembled.member_sizes,
            relative_paths=assembled.relative_paths,
            trust_key_sha256=assembled.trust_key_sha256,
        )

    with zipfile.ZipFile(io.BytesIO(assembled.bundle_bytes)) as archive:
        assert archive.comment == b""
        infos = archive.infolist()
        assert [info.filename for info in infos] == list(assembled.relative_paths)
        assert {info.compress_type for info in infos} == {zipfile.ZIP_STORED}
        assert {info.date_time for info in infos} == {(1980, 1, 1, 0, 0, 0)}
        assert {info.external_attr for info in infos} == {(0o100400) << 16}
        assert {info.create_system for info in infos} == {3}
        assert {info.flag_bits for info in infos} == {0}
        assert {info.internal_attr for info in infos} == {0}
        assert {info.extra for info in infos} == {b""}
        assert {info.comment for info in infos} == {b""}

    bundle_path = tmp_path / "local-inference-bundle.zip"
    bundle_path.write_bytes(assembled.bundle_bytes)
    verified = validate_signed_local_inference_root(
        DictRootReader(
            {name: zipfile.ZipFile(bundle_path).read(name) for name in assembled.relative_paths}
        )
    )
    assert verified.generation == 7
    assert verified.manifest_sha256 == imported.manifest_envelope_sha256
    assert verified.trust_key_sha256 == imported.public_key_sha256


def test_public_apis_normalize_boundary_failures_and_preserve_control_flow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request, signed_inventory, payloads, private_key, public_key_bytes = _fixture()
    response = _combined_response_bytes(
        request=request,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
    )

    class BrokenEd25519PublicKey:
        @staticmethod
        def from_public_bytes(public_key_bytes: bytes) -> object:
            raise RuntimeError("cryptography boundary must not leak")

    with monkeypatch.context() as scoped_patch:
        scoped_patch.setattr(
            manifest_import_module,
            "Ed25519PublicKey",
            BrokenEd25519PublicKey,
        )
        with pytest.raises(LoaderManifestImportError) as exc:
            _import_response(
                artifact_payloads=payloads,
                request=request,
                response_bytes=response,
                signed_inventory=signed_inventory,
            )
        _assert_content_free(exc)

    imported = _import_response(
        artifact_payloads=payloads,
        request=request,
        response_bytes=response,
        signed_inventory=signed_inventory,
    )

    def raise_control_flow(*args: object, **kwargs: object) -> bytes:
        raise asyncio.CancelledError

    monkeypatch.setattr(manifest_import_module, "_canonical_json_bytes", raise_control_flow)
    with pytest.raises(asyncio.CancelledError):
        assemble_local_inference_bundle_bytes(
            artifact_payloads=payloads,
            imported=imported,
            request=request,
            signed_inventory=signed_inventory,
        )


def test_loader_manifest_import_production_has_no_signing_or_external_actions() -> None:
    source = inspect.getsource(manifest_import_module)
    assert "Ed25519PrivateKey" not in source
    assert ".generate(" not in source
    assert ".sign(" not in source
    for forbidden in (
        "open(",
        "socket",
        "requests",
        "Keychain",
        "pathlib",
        "subprocess",
        "/opt",
        "redistribution",
        "runtime_loaded",
        "model_quality_claim",
    ):
        assert forbidden not in source
