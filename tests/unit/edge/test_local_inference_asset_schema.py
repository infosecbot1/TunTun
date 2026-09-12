from __future__ import annotations

import json
from dataclasses import FrozenInstanceError
from typing import cast

import pytest
from tuntun_edge.local_inference.asset_schema import (
    AssetSchemaError,
    CalibrationEvidenceArtifact,
    CalibrationEvidenceMetadata,
    ConversionRecord,
    ModelCardMetadata,
    OwnerPrivateProvenance,
    SourceArtifactHash,
    parse_calibration_evidence_json,
    parse_model_card_json,
    parse_owner_private_provenance_json,
    validate_calibration_evidence_metadata,
    validate_model_card_metadata,
    validate_owner_private_provenance,
)

REVISION = "a" * 64
SHA256 = "b" * 64
OTHER_SHA256 = "c" * 64
THRESHOLD_SHA256 = "d" * 64
LICENSE_SHA256 = "e" * 64
CONSENT_SHA256 = "f" * 64


def _canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _consent_purpose(model_id: str) -> str:
    return f"{model_id}:local-inference-training-consent.v1"


def _model_card(model_id: str = "hello-tuntun-v1") -> dict[str, object]:
    intended_use = {
        "hello-tuntun-v1": "local hello-tuntun wake-word detection only",
        "stop-tuntun-v1": "local stop-tuntun interruption detection only",
        "vad-local-v1": "local voice activity gating only",
    }[model_id]
    return {
        "consent_receipt_commitment_sha256": "not_applicable",
        "consent_receipt_generation": 0,
        "consent_receipt_purpose": "not_applicable",
        "intended_use": intended_use,
        "license": "owner-private-unresolved",
        "limitations": [
            "offline calibration evidence only",
            "not for identity or speaker recognition",
        ],
        "model_id": model_id,
        "model_quality_claim": "not_made",
        "privacy_training_data": "synthetic_or_public_only",
        "redistribution": "not_claimed",
        "revision": REVISION,
        "schema_version": "tuntun.local-inference-model-card.v1",
    }


def _consented_model_card(
    privacy_training_data: str,
    *,
    model_id: str = "hello-tuntun-v1",
) -> dict[str, object]:
    document = _model_card(model_id)
    document["privacy_training_data"] = privacy_training_data
    document["consent_receipt_commitment_sha256"] = CONSENT_SHA256
    document["consent_receipt_generation"] = 7
    document["consent_receipt_purpose"] = _consent_purpose(model_id)
    return document


def _license_evidence(
    *,
    status: str = "owner_private_unresolved",
    spdx_id: str = "NOASSERTION",
    license_evidence_sha256: str = "not_applicable",
) -> dict[str, object]:
    return {
        "license_evidence_sha256": license_evidence_sha256,
        "spdx_id": spdx_id,
        "status": status,
    }


def _owner_private_provenance(model_id: str = "hello-tuntun-v1") -> dict[str, object]:
    return {
        "conversion_records": [
            {
                "input_sha256": SHA256,
                "output_sha256": OTHER_SHA256,
                "tool_name": "tuntun-local-poc-converter",
                "tool_version": "1.0.0",
            }
        ],
        "license_evidence": _license_evidence(),
        "model_id": model_id,
        "privacy_scope": "owner_private",
        "revision": REVISION,
        "schema_version": "tuntun.local-inference-owner-private-provenance.v1",
        "source_artifacts": [
            {
                "label": "wake-calibration-fixture",
                "sha256": SHA256,
                "size_bytes": 4096,
            }
        ],
    }


def _calibration_evidence(
    model_id: str = "hello-tuntun-v1",
    *,
    quality_state: str = "accepted_for_owner_private_poc",
) -> dict[str, object]:
    profile_schema = (
        "tuntun.silero-vad-onnx-stateful.v1"
        if model_id == "vad-local-v1"
        else "tuntun.openwakeword-onnx-pipeline.v1"
    )
    quality_fields: dict[str, object]
    if quality_state == "not_evaluated":
        quality_fields = {
            "environment_coverage": [],
            "evaluation_corpus_sha256": "not_applicable",
            "false_wake_count": 0,
            "family_false_reject_count": 0,
            "family_target_utterance_count": 0,
            "quality_evidence_sha256": "not_applicable",
            "representative_duration_hours": 0,
            "representative_utterance_count": 0,
            "threshold_config_sha256": "not_applicable",
        }
    else:
        quality_fields = {
            "environment_coverage": ["quiet_home", "typical_home_noise"],
            "evaluation_corpus_sha256": OTHER_SHA256,
            "false_wake_count": 1,
            "family_false_reject_count": 5,
            "family_target_utterance_count": 100,
            "quality_evidence_sha256": SHA256,
            "representative_duration_hours": 8,
            "representative_utterance_count": 100,
            "threshold_config_sha256": THRESHOLD_SHA256,
        }
    return {
        **quality_fields,
        "calibration_report_sha256": SHA256,
        "evidence_artifacts": [
            {
                "label": "calibration-report",
                "sha256": SHA256,
                "size_bytes": 1024,
            }
        ],
        "model_id": model_id,
        "quality_evidence_schema": "tuntun.local-inference-quality-evidence.v1",
        "quality_state": quality_state,
        "revision": REVISION,
        "runtime_profile_schema": profile_schema,
        "runtime_profile_validation": "required_by_bundle_and_model_adapters",
        "schema_version": "tuntun.local-inference-calibration-evidence.v1",
    }


@pytest.mark.parametrize(
    "model_id",
    ("hello-tuntun-v1", "stop-tuntun-v1", "vad-local-v1"),
)
def test_model_card_metadata_accepts_exact_local_models_and_is_immutable(
    model_id: str,
) -> None:
    metadata = validate_model_card_metadata(_model_card(model_id))

    assert type(metadata) is ModelCardMetadata
    assert metadata.model_id == model_id
    assert metadata.model_quality_claim == "not_made"
    assert metadata.redistribution == "not_claimed"
    assert metadata.to_json_mapping() == _model_card(model_id)
    with pytest.raises(FrozenInstanceError):
        metadata.revision = "c" * 64  # type: ignore[misc]


@pytest.mark.parametrize(
    "privacy_training_data",
    (
        "owner_consented_adult_household_voice_no_identity",
        "guardian_consented_child_household_voice_no_identity",
    ),
)
def test_model_card_binds_consented_household_training_classes_to_receipt_commitment(
    privacy_training_data: str,
) -> None:
    metadata = validate_model_card_metadata(_consented_model_card(privacy_training_data))

    assert metadata.privacy_training_data == privacy_training_data
    assert metadata.consent_receipt_commitment_sha256 == CONSENT_SHA256
    assert metadata.consent_receipt_generation == 7
    assert metadata.consent_receipt_purpose == _consent_purpose("hello-tuntun-v1")


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("schema_version", "tuntun.local-inference-model-card.v2"),
        ("model_id", "unknown-v1"),
        ("revision", "main"),
        ("revision", "A" * 64),
        ("license", "GPL-3.0"),
        ("redistribution", "public"),
        ("privacy_training_data", "trained on household voices"),
        ("model_quality_claim", "accurate"),
        ("intended_use", "general speech recognition"),
        ("limitations", []),
        ("limitations", ["offline calibration evidence only", True]),
        ("consent_receipt_generation", True),
    ),
)
def test_model_card_metadata_rejects_unbounded_or_mismatched_claims(
    field: str, value: object
) -> None:
    document = _model_card()
    document[field] = value

    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        validate_model_card_metadata(document)


@pytest.mark.parametrize(
    "mutation",
    (
        "adult_without_digest",
        "child_without_generation",
        "purpose_mismatch",
        "synthetic_with_receipt",
    ),
)
def test_model_card_rejects_unsubstantiated_privacy_training_claims(mutation: str) -> None:
    if mutation == "synthetic_with_receipt":
        document = _model_card()
        document["consent_receipt_commitment_sha256"] = CONSENT_SHA256
    else:
        document = _consented_model_card("owner_consented_adult_household_voice_no_identity")
        if mutation == "adult_without_digest":
            document["consent_receipt_commitment_sha256"] = "not_applicable"
        elif mutation == "child_without_generation":
            document["privacy_training_data"] = (
                "guardian_consented_child_household_voice_no_identity"
            )
            document["consent_receipt_generation"] = 0
        elif mutation == "purpose_mismatch":
            document["consent_receipt_purpose"] = (
                "stop-tuntun-v1:local-inference-training-consent.v1"
            )

    with pytest.raises(AssetSchemaError):
        validate_model_card_metadata(document)


@pytest.mark.parametrize("mutator", ("unknown_key", "duplicate_key", "huge", "overdeep"))
def test_model_card_json_rejects_unknown_duplicate_huge_or_overdeep_inputs(mutator: str) -> None:
    document = _model_card()
    if mutator == "unknown_key":
        document["notes"] = "free-form private note"
        raw = _canonical_json_bytes(document)
    elif mutator == "duplicate_key":
        raw = (
            b'{"intended_use":"local hello-tuntun wake-word detection only",'
            b'"intended_use":"local hello-tuntun wake-word detection only"}'
        )
    elif mutator == "huge":
        raw = _canonical_json_bytes(document) + (b" " * 8193)
    else:
        document["limitations"] = [[[[["offline calibration evidence only"]]]]]
        raw = _canonical_json_bytes(document)

    with pytest.raises(AssetSchemaError):
        parse_model_card_json(raw)


def test_owner_private_provenance_accepts_hash_only_source_conversion_and_license_evidence() -> (
    None
):
    provenance = validate_owner_private_provenance(_owner_private_provenance())

    assert type(provenance) is OwnerPrivateProvenance
    assert provenance.privacy_scope == "owner_private"
    assert provenance.source_artifacts[0].label == "wake-calibration-fixture"
    assert provenance.conversion_records[0].tool_name == "tuntun-local-poc-converter"
    assert provenance.license_evidence.status == "owner_private_unresolved"
    assert provenance.to_json_mapping() == _owner_private_provenance()


def test_owner_private_provenance_accepts_silero_mit_license_digest_without_redistribution() -> (
    None
):
    document = _owner_private_provenance("vad-local-v1")
    document["license_evidence"] = _license_evidence(
        status="source_license_digest_bound",
        spdx_id="MIT",
        license_evidence_sha256=LICENSE_SHA256,
    )

    provenance = validate_owner_private_provenance(document)

    assert provenance.license_evidence.spdx_id == "MIT"
    assert provenance.license_evidence.license_evidence_sha256 == LICENSE_SHA256


@pytest.mark.parametrize(
    ("mutation", "value"),
    (
        ("source_path_key", "/Users/smishra9/private/child.wav"),
        ("source_url_key", "https://user:token@example.test/model.onnx"),
        ("credential_key", "secret-token"),
        ("household_key", "family-room"),
        ("license_url_key", "https://example.test/LICENSE"),
        ("license_path_key", "/private/LICENSE"),
        ("bad_spdx", "openWakeWord"),
        ("bad_label", "child voice /Users/private.wav"),
        ("bool_size", True),
        ("bad_tool", "curl"),
        ("bad_revision", "main"),
    ),
)
def test_owner_private_provenance_rejects_paths_credentials_identifiers_and_bad_bounds(
    mutation: str,
    value: object,
) -> None:
    document = _owner_private_provenance()
    source_artifacts = document["source_artifacts"]
    conversion_records = document["conversion_records"]
    license_evidence = document["license_evidence"]
    assert isinstance(source_artifacts, list)
    assert isinstance(conversion_records, list)
    assert isinstance(license_evidence, dict)
    source_artifact = source_artifacts[0]
    conversion_record = conversion_records[0]
    assert isinstance(source_artifact, dict)
    assert isinstance(conversion_record, dict)
    if mutation == "source_path_key":
        source_artifact["path"] = value
    elif mutation == "source_url_key":
        source_artifact["url"] = value
    elif mutation == "credential_key":
        conversion_record["credential"] = value
    elif mutation == "household_key":
        document["household_identifier"] = value
    elif mutation == "license_url_key":
        license_evidence["url"] = value
    elif mutation == "license_path_key":
        license_evidence["path"] = value
    elif mutation == "bad_spdx":
        license_evidence["spdx_id"] = value
    elif mutation == "bad_label":
        source_artifact["label"] = value
    elif mutation == "bool_size":
        source_artifact["size_bytes"] = value
    elif mutation == "bad_tool":
        conversion_record["tool_name"] = value
    elif mutation == "bad_revision":
        document["revision"] = value

    with pytest.raises(AssetSchemaError):
        validate_owner_private_provenance(document)


def test_owner_private_provenance_json_rejects_duplicate_source_labels() -> None:
    document = _owner_private_provenance()
    artifacts = document["source_artifacts"]
    assert isinstance(artifacts, list)
    artifacts.append(dict(artifacts[0]))

    with pytest.raises(AssetSchemaError):
        parse_owner_private_provenance_json(_canonical_json_bytes(document))


@pytest.mark.parametrize(
    "model_id",
    ("hello-tuntun-v1", "stop-tuntun-v1", "vad-local-v1"),
)
def test_calibration_evidence_metadata_records_hashes_quality_gates_and_runtime_profile_boundary(
    model_id: str,
) -> None:
    metadata = validate_calibration_evidence_metadata(_calibration_evidence(model_id))

    assert type(metadata) is CalibrationEvidenceMetadata
    assert metadata.model_id == model_id
    assert metadata.quality_state == "accepted_for_owner_private_poc"
    assert metadata.family_false_reject_count == 5
    assert metadata.false_wake_count == 1
    assert metadata.runtime_profile_validation == "required_by_bundle_and_model_adapters"
    assert metadata.to_json_mapping() == _calibration_evidence(model_id)


def test_calibration_evidence_allows_explicit_not_evaluated_state_without_quality_claim() -> None:
    metadata = validate_calibration_evidence_metadata(
        _calibration_evidence(quality_state="not_evaluated")
    )

    assert metadata.quality_state == "not_evaluated"
    assert metadata.quality_evidence_sha256 == "not_applicable"
    assert metadata.representative_duration_hours == 0


def test_calibration_evidence_allows_measured_not_accepted_with_failing_phase1_metrics() -> None:
    document = _calibration_evidence(quality_state="measured_not_accepted")
    document["family_false_reject_count"] = 9
    document["false_wake_count"] = 3

    metadata = validate_calibration_evidence_metadata(document)

    assert metadata.quality_state == "measured_not_accepted"
    assert metadata.family_false_reject_count == 9


@pytest.mark.parametrize(
    ("mutation", "value"),
    (
        ("runtime_profile_schema", "tuntun.silero-vad-onnx-stateful.v1"),
        ("runtime_profile_validation", "schema_only"),
        ("calibration_report_sha256", "B" * 64),
        ("method_name", "infer_score"),
        ("threshold", 0.5),
        ("frame_bytes", 2560),
        ("quality_evidence_schema", "tuntun.local-inference-quality-evidence.v2"),
        ("quality_state", "accepted"),
        ("representative_duration_hours", True),
        ("bool_size", False),
    ),
)
def test_calibration_evidence_rejects_weakened_or_duplicated_runtime_profile_claims(
    mutation: str,
    value: object,
) -> None:
    document = _calibration_evidence("hello-tuntun-v1")
    if mutation == "bool_size":
        evidence_artifacts = document["evidence_artifacts"]
        assert isinstance(evidence_artifacts, list)
        evidence_artifact = evidence_artifacts[0]
        assert isinstance(evidence_artifact, dict)
        evidence_artifact["size_bytes"] = value
    else:
        document[mutation] = value

    with pytest.raises(AssetSchemaError):
        validate_calibration_evidence_metadata(document)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("representative_duration_hours", 7),
        ("family_target_utterance_count", 0),
        ("representative_utterance_count", 0),
        ("family_false_reject_count", 6),
        ("false_wake_count", 2),
        ("quality_evidence_sha256", "not_applicable"),
        ("evaluation_corpus_sha256", "not_applicable"),
        ("threshold_config_sha256", "not_applicable"),
        ("environment_coverage", ["quiet_home"]),
    ),
)
def test_calibration_evidence_never_auto_accepts_without_sufficient_phase1_evidence(
    field: str,
    value: object,
) -> None:
    document = _calibration_evidence()
    document[field] = value

    with pytest.raises(AssetSchemaError):
        validate_calibration_evidence_metadata(document)


def test_calibration_evidence_json_rejects_duplicate_keys_and_noncanonical_json() -> None:
    duplicate = b'{"schema_version":"x","schema_version":"x"}'
    pretty = json.dumps(_calibration_evidence(), sort_keys=True, indent=2).encode("utf-8")

    with pytest.raises(AssetSchemaError):
        parse_calibration_evidence_json(duplicate)
    with pytest.raises(AssetSchemaError):
        parse_calibration_evidence_json(pretty)


def test_public_apis_reject_lone_surrogates_unhashable_and_nested_values_content_free() -> None:
    model_card = _model_card()
    model_card["limitations"] = ["\ud800"]
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        validate_model_card_metadata(model_card)
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        ModelCardMetadata(
            consent_receipt_commitment_sha256="not_applicable",
            consent_receipt_generation=0,
            consent_receipt_purpose="not_applicable",
            intended_use="local hello-tuntun wake-word detection only",
            license="owner-private-unresolved",
            limitations=cast(tuple[str, ...], (["offline calibration evidence only"],)),
            model_id="hello-tuntun-v1",
            model_quality_claim="not_made",
            privacy_training_data="synthetic_or_public_only",
            redistribution="not_claimed",
            revision=REVISION,
            schema_version="tuntun.local-inference-model-card.v1",
        )
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        SourceArtifactHash(label="\ud800", sha256=SHA256, size_bytes=1)
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        ConversionRecord(
            input_sha256=SHA256,
            output_sha256=OTHER_SHA256,
            tool_name="tuntun-local-poc-converter",
            tool_version="\ud800",
        )
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        OwnerPrivateProvenance(
            conversion_records=(),
            license_evidence=validate_owner_private_provenance(
                _owner_private_provenance()
            ).license_evidence,
            model_id="hello-tuntun-v1",
            privacy_scope="owner_private",
            revision=REVISION,
            schema_version="tuntun.local-inference-owner-private-provenance.v1",
            source_artifacts=cast(tuple[SourceArtifactHash, ...], (["nested"],)),
        )
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        CalibrationEvidenceArtifact(label="\ud800", sha256=SHA256, size_bytes=1)
    with pytest.raises(AssetSchemaError, match="local-inference-asset-schema-rejected"):
        CalibrationEvidenceMetadata(
            calibration_report_sha256=SHA256,
            environment_coverage=("quiet_home", "typical_home_noise"),
            evaluation_corpus_sha256=OTHER_SHA256,
            evidence_artifacts=cast(tuple[CalibrationEvidenceArtifact, ...], (["nested"],)),
            false_wake_count=1,
            family_false_reject_count=5,
            family_target_utterance_count=100,
            model_id="hello-tuntun-v1",
            quality_evidence_schema="tuntun.local-inference-quality-evidence.v1",
            quality_evidence_sha256=SHA256,
            quality_state="accepted_for_owner_private_poc",
            representative_duration_hours=8,
            representative_utterance_count=100,
            revision=REVISION,
            runtime_profile_schema="tuntun.openwakeword-onnx-pipeline.v1",
            runtime_profile_validation="required_by_bundle_and_model_adapters",
            schema_version="tuntun.local-inference-calibration-evidence.v1",
            threshold_config_sha256=THRESHOLD_SHA256,
        )
