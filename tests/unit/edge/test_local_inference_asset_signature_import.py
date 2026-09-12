from __future__ import annotations

import base64
import hashlib
import inspect
import json
from dataclasses import FrozenInstanceError
from typing import Any

import pytest
import tuntun_edge.local_inference.asset_signature_import as signature_import
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_edge.local_inference.asset_inventory import (
    AssetArtifactDescriptor,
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
from tuntun_edge.local_inference.asset_signature_import import (
    AssetSignatureImportError,
    SignedAssetInventory,
    build_asset_signature_response_bytes,
    import_signed_asset_inventory,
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
SIGNATURE_DOMAIN = "tuntun.local-inference-asset-inventory-signing-input.v1"
SIGNATURE_RESPONSE_SCHEMA = "tuntun.local-inference-asset-signature-response.v1"
NON_ESTABLISHED_CLAIMS = {
    "loader_manifest": "not_established",
    "loader_readiness": "not_established",
    "model_quality_claim": "not_made",
    "redistribution": "not_claimed",
    "runtime_loaded": "not_run",
}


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


def _signing_payload(inventory: UnsignedAssetInventory) -> bytes:
    return SIGNATURE_DOMAIN.encode("ascii") + b"\0" + inventory.external_signing_request_bytes


def _signed_response_pair(
    inventory: UnsignedAssetInventory,
) -> tuple[bytes, str, str, str]:
    private_key = Ed25519PrivateKey.generate()
    public_key_bytes = _public_key_bytes(private_key)
    signature = private_key.sign(_signing_payload(inventory))
    public_key_b64 = _b64(public_key_bytes)
    signature_b64 = _b64(signature)
    response_bytes = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=public_key_b64,
        signature_b64=signature_b64,
    )
    return response_bytes, public_key_b64, signature_b64, _sha256(public_key_bytes)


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


def _openwakeword_artifacts(model_id: str, purpose: str) -> ModelArtifactSet:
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
        purpose=purpose,  # type: ignore[arg-type]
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


def _inventory(*, generation: int = 7) -> UnsignedAssetInventory:
    return build_unsigned_asset_inventory(
        artifact_sets=(
            _vad_artifacts(),
            _openwakeword_artifacts("stop-tuntun-v1", "stop"),
            _openwakeword_artifacts("hello-tuntun-v1", "wake"),
        ),
        calibrations=(
            _calibration("stop-tuntun-v1"),
            _calibration("hello-tuntun-v1"),
            _calibration("vad-local-v1"),
        ),
        generation=generation,
        model_cards=(
            _model_card("stop-tuntun-v1"),
            _model_card("vad-local-v1"),
            _model_card("hello-tuntun-v1"),
        ),
        provenances=(
            _provenance("vad-local-v1"),
            _provenance("hello-tuntun-v1"),
            _provenance("stop-tuntun-v1"),
        ),
    )


def _response_mapping(response_bytes: bytes) -> dict[str, object]:
    value = json.loads(response_bytes.decode("utf-8"))
    assert isinstance(value, dict)
    return value


def _mutated_response(response_bytes: bytes, **updates: object) -> bytes:
    body = _response_mapping(response_bytes)
    body.update(updates)
    return _canonical_json_bytes(body)


def _assert_content_free_error(exc: pytest.ExceptionInfo[AssetSignatureImportError]) -> None:
    assert str(exc.value) == "local-inference-asset-signature-import-rejected"


def test_import_signed_asset_inventory_accepts_exact_canonical_response() -> None:
    inventory = _inventory()
    response_bytes, public_key_b64, signature_b64, public_key_sha256 = _signed_response_pair(
        inventory
    )

    signed = import_signed_asset_inventory(inventory=inventory, response_bytes=response_bytes)

    expected_response = {
        "algorithm": "Ed25519",
        "external_signing_request_sha256": inventory.external_signing_request_sha256,
        "generation": 7,
        "inventory_body_sha256": inventory.body_sha256,
        "non_established_claims": NON_ESTABLISHED_CLAIMS,
        "public_key_b64": public_key_b64,
        "public_key_sha256": public_key_sha256,
        "schema_version": SIGNATURE_RESPONSE_SCHEMA,
        "signature_b64": signature_b64,
        "signature_domain": SIGNATURE_DOMAIN,
    }
    assert response_bytes == _canonical_json_bytes(expected_response)
    assert signed.to_json_mapping() == expected_response
    assert signed.response_canonical_bytes == response_bytes
    assert signed.response_sha256 == _sha256(response_bytes)
    assert signed.inventory_canonical_bytes == inventory.canonical_bytes
    assert signed.inventory_body_sha256 == inventory.body_sha256
    assert signed.external_signing_request_bytes == inventory.external_signing_request_bytes
    assert signed.external_signing_request_sha256 == inventory.external_signing_request_sha256
    assert signed.public_key_b64 == public_key_b64
    assert signed.public_key_sha256 == public_key_sha256
    assert signed.signature_b64 == signature_b64
    assert signed.signature_domain == SIGNATURE_DOMAIN
    assert signed.non_established_claims == NON_ESTABLISHED_CLAIMS
    with pytest.raises(FrozenInstanceError):
        signed.response_sha256 = "0" * 64  # type: ignore[misc]


def test_response_builder_is_deterministic_and_does_not_sign() -> None:
    inventory = _inventory()
    response_bytes, public_key_b64, signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )

    rebuilt = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=public_key_b64,
        signature_b64=signature_b64,
    )

    assert rebuilt == response_bytes
    source = inspect.getsource(signature_import)
    assert "Ed25519PrivateKey" not in source
    assert ".generate(" not in source
    assert ".sign(" not in source
    for forbidden in ("open(", "socket", "requests", "Keychain", "pathlib", "subprocess"):
        assert forbidden not in source


def test_signed_inventory_constructor_is_factory_only_and_projection_is_immutable() -> None:
    inventory = _inventory()
    response_bytes, _public_key_b64, _signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )
    signed = import_signed_asset_inventory(inventory=inventory, response_bytes=response_bytes)
    canonical_response = _response_mapping(response_bytes)

    with pytest.raises(AssetSignatureImportError):
        SignedAssetInventory(
            external_signing_request_bytes=inventory.external_signing_request_bytes,
            external_signing_request_sha256=inventory.external_signing_request_sha256,
            inventory_body_sha256=inventory.body_sha256,
            inventory_canonical_bytes=inventory.canonical_bytes,
            non_established_claims=NON_ESTABLISHED_CLAIMS,
            public_key_b64="A" * 44,
            public_key_sha256="0" * 64,
            response_canonical_bytes=response_bytes,
            response_sha256=_sha256(response_bytes),
            signature_b64="A" * 88,
            signature_domain=SIGNATURE_DOMAIN,
        )

    projection = signed.to_json_mapping()
    projection["generation"] = 8
    claims = projection["non_established_claims"]
    assert isinstance(claims, dict)
    claims["runtime_loaded"] = "loaded"

    assert signed.to_json_mapping() == canonical_response
    assert signed.response_canonical_bytes == response_bytes
    assert signed.response_sha256 == _sha256(response_bytes)


def test_import_rejects_replay_against_another_inventory_generation() -> None:
    response_bytes, _public_key_b64, _signature_b64, _public_key_sha256 = _signed_response_pair(
        _inventory(generation=7)
    )

    with pytest.raises(AssetSignatureImportError) as exc:
        import_signed_asset_inventory(
            inventory=_inventory(generation=8),
            response_bytes=response_bytes,
        )

    _assert_content_free_error(exc)


@pytest.mark.parametrize(
    ("mutation", "expected_field"),
    (
        ("algorithm", "not-ed25519"),
        ("external_signing_request_sha256", "0" * 64),
        ("generation", 8),
        ("inventory_body_sha256", "0" * 64),
        ("public_key_sha256", "0" * 64),
        ("schema_version", "wrong-schema"),
        ("signature_domain", "tuntun.local-inference-manifest.v1"),
    ),
)
def test_import_rejects_response_field_tampering(mutation: str, expected_field: object) -> None:
    inventory = _inventory()
    response_bytes, _public_key_b64, _signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )

    with pytest.raises(AssetSignatureImportError):
        import_signed_asset_inventory(
            inventory=inventory,
            response_bytes=_mutated_response(response_bytes, **{mutation: expected_field}),
        )


def test_import_rejects_wrong_public_key_or_signature() -> None:
    inventory = _inventory()
    response_bytes, _public_key_b64, signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )
    other_private_key = Ed25519PrivateKey.generate()
    wrong_public_key_b64 = _b64(_public_key_bytes(other_private_key))
    wrong_public_response = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=wrong_public_key_b64,
        signature_b64=signature_b64,
    )
    wrong_signature = other_private_key.sign(_signing_payload(inventory))
    public_key_b64 = _response_mapping(response_bytes)["public_key_b64"]
    assert isinstance(public_key_b64, str)
    wrong_signature_response = build_asset_signature_response_bytes(
        inventory=inventory,
        public_key_b64=public_key_b64,
        signature_b64=_b64(wrong_signature),
    )

    for bad_response in (wrong_public_response, wrong_signature_response):
        with pytest.raises(AssetSignatureImportError):
            import_signed_asset_inventory(inventory=inventory, response_bytes=bad_response)


@pytest.mark.parametrize(
    "mutator",
    (
        lambda response: json.dumps(_response_mapping(response), indent=2).encode("utf-8"),
        lambda response: response.replace(
            b'"algorithm":"Ed25519"',
            b'"algorithm":"Ed25519","algorithm":"Ed25519"',
            1,
        ),
        lambda response: _mutated_response(response, extra="not-allowed"),
    ),
)
def test_import_rejects_noncanonical_duplicate_or_extra_fields(
    mutator: Any,
) -> None:
    inventory = _inventory()
    response_bytes, _public_key_b64, _signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )

    with pytest.raises(AssetSignatureImportError):
        import_signed_asset_inventory(inventory=inventory, response_bytes=mutator(response_bytes))


@pytest.mark.parametrize(
    "updates",
    (
        {"public_key_b64": base64.b64encode(b"0" * 31).decode("ascii")},
        {"public_key_b64": base64.urlsafe_b64encode(b"\xfb" * 32).decode("ascii")},
        {"public_key_b64": base64.b64encode(b"0" * 32).decode("ascii").rstrip("=")},
        {"signature_b64": base64.b64encode(b"0" * 63).decode("ascii")},
        {"signature_b64": base64.b64encode(b"0" * 64).decode("ascii").rstrip("=")},
        {"non_established_claims": {"runtime_loaded": "not_run"}},
        {"generation": True},
    ),
)
def test_import_rejects_malformed_types_bounds_and_base64(
    updates: dict[str, object],
) -> None:
    inventory = _inventory()
    response_bytes, _public_key_b64, _signature_b64, _public_key_sha256 = _signed_response_pair(
        inventory
    )

    with pytest.raises(AssetSignatureImportError):
        import_signed_asset_inventory(
            inventory=inventory,
            response_bytes=_mutated_response(response_bytes, **updates),
        )


def test_import_rejects_non_bytes_response() -> None:
    with pytest.raises(AssetSignatureImportError):
        import_signed_asset_inventory(
            inventory=_inventory(),
            response_bytes=True,  # type: ignore[arg-type]
        )


def test_public_errors_are_content_free() -> None:
    inventory = _inventory()

    with pytest.raises(AssetSignatureImportError) as exc:
        import_signed_asset_inventory(inventory=inventory, response_bytes=b"{}")

    _assert_content_free_error(exc)
