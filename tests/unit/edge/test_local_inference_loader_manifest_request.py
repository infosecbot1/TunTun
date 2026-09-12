from __future__ import annotations

import asyncio
import base64
import hashlib
import inspect
import json
from dataclasses import FrozenInstanceError

import pytest
import tuntun_edge.local_inference.loader_manifest_request as manifest_request_module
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
    ASSET_SIGNATURE_ALGORITHM,
    ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION,
    SignedAssetInventory,
    build_asset_signature_response_bytes,
    import_signed_asset_inventory,
)
from tuntun_edge.local_inference.asset_signature_import import (
    NON_ESTABLISHED_CLAIMS as INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS,
)
from tuntun_edge.local_inference.bundle import (
    GOVERNED_ONNX_RUNTIME_FACTORY,
    GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
    GOVERNED_ONNX_RUNTIME_MODULE,
    GOVERNED_ONNX_RUNTIME_NAME,
    GOVERNED_ONNX_RUNTIME_VERSION,
    LOCAL_INFERENCE_MANIFEST_DOMAIN,
    _parse_signed_envelope,
    _verify_signed_envelope,
)
from tuntun_edge.local_inference.loader_manifest_request import (
    LoaderManifestArtifactPayload,
    LoaderManifestRequestError,
    UnsignedLoaderManifestRequest,
    build_loader_manifest_signing_request,
)

REVISION = "a" * 64
QUALITY_SHA256 = "f" * 64
CORPUS_SHA256 = "1" * 64
THRESHOLD_SHA256 = "2" * 64
SOURCE_SHA256 = "3" * 64
CONVERSION_SHA256 = "4" * 64
LOADER_MANIFEST_REQUEST_SCHEMA = "tuntun.local-inference-loader-manifest-signing-request.v1"
NON_ESTABLISHED_CLAIMS = {
    "loader_manifest_signature": "not_imported",
    "loader_readiness": "not_established",
    "model_quality_claim": "not_made",
    "redistribution": "not_claimed",
    "runtime_loaded": "not_run",
}
WAKE_MEL_BYTES = b"governed-onnx-wake-melspectrogram-model"
WAKE_EMBED_BYTES = b"governed-onnx-wake-embedding-model"
WAKE_MODEL_BYTES = b"governed-onnx-wake-classifier-model"
STOP_MEL_BYTES = b"governed-onnx-stop-melspectrogram-model"
STOP_EMBED_BYTES = b"governed-onnx-stop-embedding-model"
STOP_MODEL_BYTES = b"governed-onnx-stop-classifier-model"
VAD_MODEL_BYTES = b"governed-onnx-silero-vad-model"
_SIGNED_INVENTORY_FIELDS = (
    "external_signing_request_bytes",
    "external_signing_request_sha256",
    "inventory_body_sha256",
    "inventory_canonical_bytes",
    "non_established_claims",
    "public_key_b64",
    "public_key_sha256",
    "response_canonical_bytes",
    "response_sha256",
    "signature_b64",
    "signature_domain",
)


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


def _fixture_with_key(
    *,
    generation: int = 7,
    hello_calibration: bytes | None = None,
) -> tuple[
    SignedAssetInventory,
    tuple[LoaderManifestArtifactPayload, ...],
    Ed25519PrivateKey,
    bytes,
]:
    hello_cal = (
        _openwakeword_calibration_bytes() if hello_calibration is None else hello_calibration
    )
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
        generation=generation,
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
    signature = private_key.sign(
        ASSET_INVENTORY_SIGNATURE_DOMAIN.encode("ascii")
        + b"\0"
        + inventory.external_signing_request_bytes
    )
    response_bytes = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=_b64(public_key_bytes),
        signature_b64=_b64(signature),
    )
    signed = import_signed_asset_inventory(inventory=inventory, response_bytes=response_bytes)
    payloads = tuple(
        _payload(model_id=model_id, filename=filename, payload=payload)
        for model_id, files in (
            (HELLO_WAKE_MODEL_ID, hello_files),
            (STOP_KEYWORD_MODEL_ID, stop_files),
            ("vad-local-v1", vad_files),
        )
        for filename, payload in files
    )
    return signed, payloads, private_key, public_key_bytes


def _fixture(
    *,
    generation: int = 7,
    hello_calibration: bytes | None = None,
) -> tuple[SignedAssetInventory, tuple[LoaderManifestArtifactPayload, ...]]:
    signed, payloads, _private_key, _public_key_bytes = _fixture_with_key(
        generation=generation,
        hello_calibration=hello_calibration,
    )
    return signed, payloads


def _clone_signed_inventory_with_overrides(
    signed: SignedAssetInventory,
    **overrides: object,
) -> SignedAssetInventory:
    forged = object.__new__(SignedAssetInventory)
    for field_name in _SIGNED_INVENTORY_FIELDS:
        object.__setattr__(
            forged, field_name, overrides.get(field_name, getattr(signed, field_name))
        )
    return forged


def _assert_content_free_rejection(
    exc: pytest.ExceptionInfo[LoaderManifestRequestError],
) -> None:
    assert str(exc.value) == "local-inference-loader-manifest-request-rejected"
    assert exc.value.__cause__ is None
    assert exc.value.__context__ is None


def _mapping_from_bytes(value: bytes) -> dict[str, object]:
    parsed = json.loads(value.decode("utf-8"))
    assert isinstance(parsed, dict)
    return parsed


def _forge_signed_inventory_with_body(
    *,
    inventory_body: dict[str, object],
    private_key: Ed25519PrivateKey,
    public_key_bytes: bytes,
    signed: SignedAssetInventory,
) -> SignedAssetInventory:
    inventory_bytes = _canonical_json_bytes(inventory_body)
    inventory_body_sha256 = _sha256(inventory_bytes)
    request = _mapping_from_bytes(signed.external_signing_request_bytes)
    request["body_sha256"] = inventory_body_sha256
    request_bytes = _canonical_json_bytes(request)
    request_sha256 = _sha256(request_bytes)
    signature_b64 = _b64(
        private_key.sign(ASSET_INVENTORY_SIGNATURE_DOMAIN.encode("ascii") + b"\0" + request_bytes)
    )
    public_key_b64 = _b64(public_key_bytes)
    response_body = {
        "algorithm": ASSET_SIGNATURE_ALGORITHM,
        "external_signing_request_sha256": request_sha256,
        "generation": request["generation"],
        "inventory_body_sha256": inventory_body_sha256,
        "non_established_claims": dict(INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS),
        "public_key_b64": public_key_b64,
        "public_key_sha256": _sha256(public_key_bytes),
        "schema_version": ASSET_SIGNATURE_RESPONSE_SCHEMA_VERSION,
        "signature_b64": signature_b64,
        "signature_domain": ASSET_INVENTORY_SIGNATURE_DOMAIN,
    }
    response_bytes = _canonical_json_bytes(response_body)
    forged = object.__new__(SignedAssetInventory)
    object.__setattr__(forged, "external_signing_request_bytes", request_bytes)
    object.__setattr__(forged, "external_signing_request_sha256", request_sha256)
    object.__setattr__(forged, "inventory_body_sha256", inventory_body_sha256)
    object.__setattr__(forged, "inventory_canonical_bytes", inventory_bytes)
    object.__setattr__(
        forged,
        "non_established_claims",
        dict(INVENTORY_SIGNATURE_NON_ESTABLISHED_CLAIMS),
    )
    object.__setattr__(forged, "public_key_b64", public_key_b64)
    object.__setattr__(forged, "public_key_sha256", _sha256(public_key_bytes))
    object.__setattr__(forged, "response_canonical_bytes", response_bytes)
    object.__setattr__(forged, "response_sha256", _sha256(response_bytes))
    object.__setattr__(forged, "signature_b64", signature_b64)
    object.__setattr__(forged, "signature_domain", ASSET_INVENTORY_SIGNATURE_DOMAIN)
    return forged


def _expected_model_entry(
    *,
    frame_bytes: int,
    frame_label: str,
    method_name: str,
    model_id: str,
    purpose: str,
    files: tuple[tuple[str, bytes], ...],
) -> dict[str, object]:
    return {
        "calibration_report_sha256": _sha256(files[-1][1]),
        "files": [
            {"path": filename, "sha256": _sha256(payload), "size": len(payload)}
            for filename, payload in files
        ],
        "frame_bytes": frame_bytes,
        "frame_label": frame_label,
        "loaded_sha256": _sha256(b"".join(payload for _filename, payload in files)),
        "method_name": method_name,
        "model_id": model_id,
        "purpose": purpose,
        "revision": REVISION,
    }


def test_loader_manifest_request_builds_canonical_manifest_and_signing_payload() -> None:
    signed, payloads = _fixture()
    result = build_loader_manifest_signing_request(
        artifact_payloads=tuple(reversed(payloads)),
        signed_inventory=signed,
    )

    hello_files = (
        ("melspectrogram.onnx", WAKE_MEL_BYTES),
        ("embedding_model.onnx", WAKE_EMBED_BYTES),
        ("model.onnx", WAKE_MODEL_BYTES),
        ("calibration-report.json", _openwakeword_calibration_bytes()),
    )
    stop_files = (
        ("melspectrogram.onnx", STOP_MEL_BYTES),
        ("embedding_model.onnx", STOP_EMBED_BYTES),
        ("model.onnx", STOP_MODEL_BYTES),
        ("calibration-report.json", _openwakeword_calibration_bytes()),
    )
    vad_files = (
        ("model.onnx", VAD_MODEL_BYTES),
        ("calibration-report.json", _vad_calibration_bytes()),
    )
    expected_manifest = {
        "generation": 7,
        "models": [
            _expected_model_entry(
                files=hello_files,
                frame_bytes=WAKE_FRAME_BYTES,
                frame_label="wake-frame-contract",
                method_name="infer_score",
                model_id=HELLO_WAKE_MODEL_ID,
                purpose="wake",
            ),
            _expected_model_entry(
                files=stop_files,
                frame_bytes=WAKE_FRAME_BYTES,
                frame_label="stop-frame-contract",
                method_name="infer_score",
                model_id=STOP_KEYWORD_MODEL_ID,
                purpose="stop",
            ),
            _expected_model_entry(
                files=vad_files,
                frame_bytes=VAD_FRAME_BYTES,
                frame_label="vad-frame-contract",
                method_name="infer_voice_score",
                model_id="vad-local-v1",
                purpose="vad",
            ),
        ],
        "runtime": {
            "factory": GOVERNED_ONNX_RUNTIME_FACTORY,
            "import_module": GOVERNED_ONNX_RUNTIME_MODULE,
            "inventory_sha256": GOVERNED_ONNX_RUNTIME_INVENTORY_SHA256,
            "name": GOVERNED_ONNX_RUNTIME_NAME,
            "runtime_download": False,
            "version": GOVERNED_ONNX_RUNTIME_VERSION,
        },
    }
    expected_request = {
        "generation": 7,
        "inventory_body_sha256": signed.inventory_body_sha256,
        "inventory_external_signing_request_sha256": signed.external_signing_request_sha256,
        "inventory_public_key_sha256": signed.public_key_sha256,
        "inventory_signature_response_sha256": signed.response_sha256,
        "manifest_body_sha256": _sha256(_canonical_json_bytes(expected_manifest)),
        "non_established_claims": NON_ESTABLISHED_CLAIMS,
        "schema_version": LOADER_MANIFEST_REQUEST_SCHEMA,
        "signature_payload_kind": "domain-nul-manifest-body",
        "signature_payload_sha256": _sha256(
            LOCAL_INFERENCE_MANIFEST_DOMAIN.encode("ascii")
            + b"\0"
            + _canonical_json_bytes(expected_manifest)
        ),
        "signature_domain": LOCAL_INFERENCE_MANIFEST_DOMAIN,
    }

    assert result.manifest_body_canonical_bytes == _canonical_json_bytes(expected_manifest)
    assert result.manifest_body_sha256 == expected_request["manifest_body_sha256"]
    assert result.to_manifest_body_mapping() == expected_manifest
    assert result.external_signing_request == expected_request
    assert result.external_signing_request_bytes == _canonical_json_bytes(expected_request)
    assert result.external_signing_request_sha256 == _sha256(result.external_signing_request_bytes)
    assert result.signed_inventory_response_sha256 == signed.response_sha256
    assert result.inventory_body_sha256 == signed.inventory_body_sha256
    assert result.signature_payload_bytes == (
        LOCAL_INFERENCE_MANIFEST_DOMAIN.encode("ascii")
        + b"\0"
        + result.manifest_body_canonical_bytes
    )
    assert result.signature_payload_sha256 == _sha256(result.signature_payload_bytes)
    assert result.generation == 7
    with pytest.raises(FrozenInstanceError):
        result.generation = 8  # type: ignore[misc]


def test_loader_manifest_request_output_is_factory_only_and_projection_immutable() -> None:
    signed, payloads = _fixture()
    result = build_loader_manifest_signing_request(
        artifact_payloads=payloads,
        signed_inventory=signed,
    )
    original_body = _mapping_from_bytes(result.manifest_body_canonical_bytes)
    original_request = _mapping_from_bytes(result.external_signing_request_bytes)

    with pytest.raises(LoaderManifestRequestError):
        UnsignedLoaderManifestRequest(
            external_signing_request_bytes=result.external_signing_request_bytes,
            external_signing_request_sha256=result.external_signing_request_sha256,
            generation=7,
            inventory_body_sha256=signed.inventory_body_sha256,
            manifest_body_canonical_bytes=result.manifest_body_canonical_bytes,
            manifest_body_sha256=result.manifest_body_sha256,
            signature_payload_bytes=result.signature_payload_bytes,
            signature_payload_sha256=result.signature_payload_sha256,
            signed_inventory_response_sha256=signed.response_sha256,
        )

    projected_body = result.to_manifest_body_mapping()
    projected_body["generation"] = 8
    projected_request = result.external_signing_request
    projected_request["generation"] = 8

    assert result.to_manifest_body_mapping() == original_body
    assert result.external_signing_request == original_request


@pytest.mark.parametrize("mutation", ("missing", "duplicate", "extra"))
def test_loader_manifest_request_rejects_non_exact_payload_set(mutation: str) -> None:
    signed, payloads = _fixture()
    if mutation == "missing":
        bad_payloads = payloads[:-1]
    elif mutation == "duplicate":
        bad_payloads = (*payloads, payloads[0])
    else:
        bad_payloads = (
            *payloads,
            _payload(model_id=HELLO_WAKE_MODEL_ID, filename="extra.onnx", payload=b"extra"),
        )

    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=bad_payloads,
            signed_inventory=signed,
        )


def test_loader_manifest_request_rejects_wrong_payload_bytes_and_non_bytes() -> None:
    signed, payloads = _fixture()
    wrong_bytes = LoaderManifestArtifactPayload(
        filename=payloads[0].filename,
        model_id=payloads[0].model_id,
        payload=payloads[0].payload + b"x",
        revision=payloads[0].revision,
    )
    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=(wrong_bytes, *payloads[1:]),
            signed_inventory=signed,
        )
    with pytest.raises(LoaderManifestRequestError):
        LoaderManifestArtifactPayload(
            filename=payloads[0].filename,
            model_id=payloads[0].model_id,
            payload=bytearray(payloads[0].payload),  # type: ignore[arg-type]
            revision=payloads[0].revision,
        )


def test_loader_manifest_request_rejects_noncanonical_calibration_profile() -> None:
    pretty_calibration = json.dumps(
        json.loads(_openwakeword_calibration_bytes().decode("utf-8")),
        indent=2,
    ).encode("utf-8")
    signed, payloads = _fixture(hello_calibration=pretty_calibration)

    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=signed,
        )


def test_loader_manifest_request_rejects_forged_or_replayed_signed_inventory() -> None:
    signed, payloads = _fixture(generation=7)
    replayed, _replayed_payloads = _fixture(generation=8)
    forged = _clone_signed_inventory_with_overrides(
        signed,
        external_signing_request_bytes=replayed.external_signing_request_bytes,
        external_signing_request_sha256=replayed.external_signing_request_sha256,
    )

    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "missing_model_id",
        "missing_artifact_sha256",
        "missing_metadata_digest",
        "missing_runtime_factory",
    ),
)
def test_loader_manifest_request_rejects_missing_nested_inventory_keys_content_free(
    mutation: str,
) -> None:
    signed, payloads, private_key, public_key_bytes = _fixture_with_key()
    body = _mapping_from_bytes(signed.inventory_canonical_bytes)
    if mutation == "missing_runtime_factory":
        runtime = body["runtime"]
        assert isinstance(runtime, dict)
        del runtime["factory"]
    else:
        models = body["models"]
        assert isinstance(models, list)
        first_model = models[0]
        assert isinstance(first_model, dict)
        if mutation == "missing_model_id":
            del first_model["model_id"]
        elif mutation == "missing_metadata_digest":
            metadata_digests = first_model["metadata_digests"]
            assert isinstance(metadata_digests, dict)
            del metadata_digests["provenance_sha256"]
        elif mutation == "missing_artifact_sha256":
            artifacts = first_model["artifacts"]
            assert isinstance(artifacts, list)
            first_artifact = artifacts[0]
            assert isinstance(first_artifact, dict)
            del first_artifact["sha256"]
    forged = _forge_signed_inventory_with_body(
        inventory_body=body,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
        signed=signed,
    )

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )

    _assert_content_free_rejection(exc)


@pytest.mark.parametrize(
    "mutation",
    (
        "schema_version",
        "generation",
        "runtime",
        "materialization_claims",
        "model_extra_key",
        "runtime_profile_schema",
        "metadata_digests",
        "artifact_extra_key",
        "artifact_order",
    ),
)
def test_loader_manifest_request_revalidates_signed_inventory_semantics(
    mutation: str,
) -> None:
    signed, payloads, private_key, public_key_bytes = _fixture_with_key()
    body = _mapping_from_bytes(signed.inventory_canonical_bytes)
    if mutation == "schema_version":
        body["schema_version"] = "wrong-schema"
    elif mutation == "generation":
        body["generation"] = True
    elif mutation == "runtime":
        runtime = body["runtime"]
        assert isinstance(runtime, dict)
        runtime["name"] = "attacker-runtime"
    elif mutation == "materialization_claims":
        body["materialization_claims"] = {"runtime_loaded": "not_run"}
    else:
        models = body["models"]
        assert isinstance(models, list)
        first_model = models[0]
        assert isinstance(first_model, dict)
        if mutation == "model_extra_key":
            first_model["extra"] = "not-allowed"
        elif mutation == "runtime_profile_schema":
            first_model["runtime_profile_schema"] = "wrong-profile"
        elif mutation == "metadata_digests":
            first_model["metadata_digests"] = {"model_card_sha256": "0" * 64}
        else:
            artifacts = first_model["artifacts"]
            assert isinstance(artifacts, list)
            first_artifact = artifacts[0]
            assert isinstance(first_artifact, dict)
            if mutation == "artifact_extra_key":
                first_artifact["path"] = first_artifact["filename"]
            elif mutation == "artifact_order":
                artifacts[0], artifacts[1] = artifacts[1], artifacts[0]
    forged = _forge_signed_inventory_with_body(
        inventory_body=body,
        private_key=private_key,
        public_key_bytes=public_key_bytes,
        signed=signed,
    )

    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )


def test_loader_manifest_request_rebinds_signed_inventory_dataclass_fields() -> None:
    signed, payloads = _fixture()
    forged = _clone_signed_inventory_with_overrides(
        signed,
        non_established_claims={"runtime_loaded": "loaded"},
    )

    with pytest.raises(LoaderManifestRequestError):
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )


@pytest.mark.parametrize(
    "field_name",
    ("external_signing_request_sha256", "inventory_body_sha256"),
)
def test_loader_manifest_request_normalizes_hostile_string_slot_equality(
    field_name: str,
) -> None:
    signed, payloads = _fixture()
    forged = _clone_signed_inventory_with_overrides(
        signed,
        **{field_name: _HostileEquality()},
    )

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )

    _assert_content_free_rejection(exc)


def test_loader_manifest_request_normalizes_hostile_non_established_claims() -> None:
    signed, payloads = _fixture()
    forged = _clone_signed_inventory_with_overrides(
        signed,
        non_established_claims=_HostileEquality(),
    )

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=forged,
        )

    _assert_content_free_rejection(exc)


def test_loader_manifest_request_normalizes_calibration_validator_runtime_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signed, payloads = _fixture()

    def raise_runtime(*args: object, **kwargs: object) -> None:
        raise RuntimeError("calibration collaborator failure must not leak")

    monkeypatch.setattr(manifest_request_module, "_validate_calibration_profile", raise_runtime)

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=signed,
        )

    _assert_content_free_rejection(exc)


def test_loader_manifest_request_normalizes_ed25519_boundary_runtime_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signed, payloads = _fixture()

    class BrokenEd25519PublicKey:
        @staticmethod
        def from_public_bytes(public_key_bytes: bytes) -> object:
            raise RuntimeError("cryptography boundary failure must not leak")

    monkeypatch.setattr(manifest_request_module, "Ed25519PublicKey", BrokenEd25519PublicKey)

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=signed,
        )

    _assert_content_free_rejection(exc)


@pytest.mark.parametrize(
    "exception_type",
    (asyncio.CancelledError, KeyboardInterrupt, SystemExit, GeneratorExit),
)
def test_loader_manifest_request_preserves_control_flow_exceptions(
    monkeypatch: pytest.MonkeyPatch,
    exception_type: type[BaseException],
) -> None:
    signed, payloads = _fixture()

    def raise_control_flow(*args: object, **kwargs: object) -> None:
        raise exception_type()

    monkeypatch.setattr(
        manifest_request_module,
        "_validate_calibration_profile",
        raise_control_flow,
    )

    with pytest.raises(exception_type):
        build_loader_manifest_signing_request(
            artifact_payloads=payloads,
            signed_inventory=signed,
        )


def test_signature_payload_bytes_verify_with_existing_loader_envelope_verifier() -> None:
    signed, payloads = _fixture()
    result = build_loader_manifest_signing_request(
        artifact_payloads=payloads,
        signed_inventory=signed,
    )
    private_key = Ed25519PrivateKey.generate()
    public_key_bytes = _public_key_bytes(private_key)
    signature = private_key.sign(result.signature_payload_bytes)
    envelope_bytes = _canonical_json_bytes(
        {
            "body": result.to_manifest_body_mapping(),
            "schema_version": LOCAL_INFERENCE_MANIFEST_DOMAIN,
            "signature_b64": _b64(signature),
        }
    )
    envelope = _parse_signed_envelope(
        envelope_bytes,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
    )

    _verify_signed_envelope(
        envelope,
        domain=LOCAL_INFERENCE_MANIFEST_DOMAIN,
        public_key_bytes=public_key_bytes,
    )


def test_loader_manifest_request_rejects_list_payload_container_and_content_free() -> None:
    signed, payloads = _fixture()

    with pytest.raises(LoaderManifestRequestError) as exc:
        build_loader_manifest_signing_request(
            artifact_payloads=list(payloads),
            signed_inventory=signed,
        )

    assert str(exc.value) == "local-inference-loader-manifest-request-rejected"


def test_loader_manifest_request_production_has_no_signing_or_provider_actions() -> None:
    source = inspect.getsource(manifest_request_module)
    assert "Ed25519PrivateKey" not in source
    assert ".generate(" not in source
    assert ".sign(" not in source
    for forbidden in ("open(", "socket", "requests", "Keychain", "pathlib", "subprocess"):
        assert forbidden not in source
