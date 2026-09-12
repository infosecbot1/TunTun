"""Closed offline asset metadata validators for local-inference POC artifacts."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal, cast

MODEL_CARD_SCHEMA_VERSION: Final = "tuntun.local-inference-model-card.v1"
OWNER_PRIVATE_PROVENANCE_SCHEMA_VERSION: Final = (
    "tuntun.local-inference-owner-private-provenance.v1"
)
CALIBRATION_EVIDENCE_SCHEMA_VERSION: Final = "tuntun.local-inference-calibration-evidence.v1"
QUALITY_EVIDENCE_SCHEMA_VERSION: Final = "tuntun.local-inference-quality-evidence.v1"
HELLO_TUNTUN_MODEL_ID: Final = "hello-tuntun-v1"
STOP_TUNTUN_MODEL_ID: Final = "stop-tuntun-v1"
LOCAL_VAD_MODEL_ID: Final = "vad-local-v1"
OPENWAKEWORD_ONNX_PIPELINE_SCHEMA: Final = "tuntun.openwakeword-onnx-pipeline.v1"
SILERO_VAD_ONNX_STATEFUL_SCHEMA: Final = "tuntun.silero-vad-onnx-stateful.v1"
MODEL_QUALITY_CLAIM_NOT_MADE: Final = "not_made"
SYNTHETIC_OR_PUBLIC_ONLY: Final = "synthetic_or_public_only"
ADULT_HOUSEHOLD_CONSENTED: Final = "owner_consented_adult_household_voice_no_identity"
CHILD_HOUSEHOLD_GUARDIAN_CONSENTED: Final = "guardian_consented_child_household_voice_no_identity"
OWNER_PRIVATE_SCOPE: Final = "owner_private"
RUNTIME_PROFILE_VALIDATION: Final = "required_by_bundle_and_model_adapters"
NOT_APPLICABLE: Final = "not_applicable"
REDISTRIBUTION_NOT_CLAIMED: Final = "not_claimed"
MAX_ASSET_JSON_BYTES: Final = 8_192
MAX_JSON_DEPTH: Final = 6
MAX_ASSET_STRING_BYTES: Final = 512
MAX_ARTIFACT_SIZE_BYTES: Final = 4_000_000_000
MAX_LIMITATIONS: Final = 8
MAX_SOURCE_ARTIFACTS: Final = 32
MAX_CONVERSION_RECORDS: Final = 32
MAX_EVIDENCE_ARTIFACTS: Final = 16
MAX_SAFE_INTEGER: Final = 9_007_199_254_740_991
MAX_REPRESENTATIVE_HOURS: Final = 10_000
MAX_REPRESENTATIVE_UTTERANCES: Final = 1_000_000
MAX_FALSE_WAKE_COUNT: Final = 1_000_000

ModelId = Literal["hello-tuntun-v1", "stop-tuntun-v1", "vad-local-v1"]
RuntimeProfileSchema = Literal[
    "tuntun.openwakeword-onnx-pipeline.v1",
    "tuntun.silero-vad-onnx-stateful.v1",
]
PrivacyTrainingData = Literal[
    "synthetic_or_public_only",
    "owner_consented_adult_household_voice_no_identity",
    "guardian_consented_child_household_voice_no_identity",
]
ModelCardLicense = Literal[
    "owner-private-unresolved",
    "owner-private-accepted",
    "source-license-bound-in-provenance",
]
LicenseEvidenceStatus = Literal[
    "source_license_digest_bound",
    "owner_private_unresolved",
    "owner_private_accepted",
]
QualityState = Literal[
    "not_evaluated",
    "measured_not_accepted",
    "accepted_for_owner_private_poc",
]

_REVISION: Final = re.compile(r"^[0-9a-f]{40,64}$")
_DIGEST: Final = re.compile(r"^[0-9a-f]{64}$")
_SAFE_LABEL: Final = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_TOOL_VERSION: Final = re.compile(r"^[0-9][0-9A-Za-z.+-]{0,31}$")
_MODEL_IDS: Final[frozenset[str]] = frozenset(
    (HELLO_TUNTUN_MODEL_ID, STOP_TUNTUN_MODEL_ID, LOCAL_VAD_MODEL_ID)
)
_MODEL_INTENDED_USE: Final = MappingProxyType(
    {
        HELLO_TUNTUN_MODEL_ID: "local hello-tuntun wake-word detection only",
        STOP_TUNTUN_MODEL_ID: "local stop-tuntun interruption detection only",
        LOCAL_VAD_MODEL_ID: "local voice activity gating only",
    }
)
_MODEL_RUNTIME_PROFILE_SCHEMA: Final = MappingProxyType(
    {
        HELLO_TUNTUN_MODEL_ID: OPENWAKEWORD_ONNX_PIPELINE_SCHEMA,
        STOP_TUNTUN_MODEL_ID: OPENWAKEWORD_ONNX_PIPELINE_SCHEMA,
        LOCAL_VAD_MODEL_ID: SILERO_VAD_ONNX_STATEFUL_SCHEMA,
    }
)
_ALLOWED_LIMITATIONS: Final[frozenset[str]] = frozenset(
    (
        "offline calibration evidence only",
        "not for identity or speaker recognition",
        "requires signed bundle runtime calibration validation",
        "no model quality claim",
    )
)
_ALLOWED_MODEL_CARD_LICENSES: Final[frozenset[str]] = frozenset(
    ("owner-private-unresolved", "owner-private-accepted", "source-license-bound-in-provenance")
)
_ALLOWED_PRIVACY_TRAINING_DATA: Final[frozenset[str]] = frozenset(
    (SYNTHETIC_OR_PUBLIC_ONLY, ADULT_HOUSEHOLD_CONSENTED, CHILD_HOUSEHOLD_GUARDIAN_CONSENTED)
)
_ALLOWED_TOOLS: Final[frozenset[str]] = frozenset(
    (
        "openwakeword-export",
        "silero-vad-export",
        "onnx-simplifier",
        "onnxruntime-quantization",
        "tuntun-calibration-packager",
        "tuntun-local-poc-converter",
    )
)
_SOURCE_LICENSE_SPDX: Final[frozenset[str]] = frozenset(
    ("MIT", "Apache-2.0", "BSD-3-Clause", "CC-BY-4.0")
)
_OWNER_PRIVATE_LICENSE_STATUSES: Final[frozenset[str]] = frozenset(
    ("owner_private_unresolved", "owner_private_accepted")
)
_QUALITY_STATES: Final[frozenset[str]] = frozenset(
    ("not_evaluated", "measured_not_accepted", "accepted_for_owner_private_poc")
)
_ENVIRONMENT_COVERAGE_CLASSES: Final[frozenset[str]] = frozenset(
    ("quiet_home", "typical_home_noise", "playback_audio_nearby", "far_field_room")
)
_ACCEPTED_REQUIRED_ENVIRONMENT_COVERAGE: Final[frozenset[str]] = frozenset(
    ("quiet_home", "typical_home_noise")
)


class AssetSchemaError(RuntimeError):
    """Content-free local-inference asset metadata rejection."""

    def __init__(self) -> None:
        super().__init__("local-inference-asset-schema-rejected")


@dataclass(frozen=True, slots=True)
class ModelCardMetadata:
    schema_version: Literal["tuntun.local-inference-model-card.v1"]
    model_id: ModelId
    revision: str
    intended_use: str
    limitations: tuple[str, ...]
    license: ModelCardLicense
    redistribution: Literal["not_claimed"]
    privacy_training_data: PrivacyTrainingData
    consent_receipt_commitment_sha256: str
    consent_receipt_generation: int
    consent_receipt_purpose: str
    model_quality_claim: Literal["not_made"]

    def __post_init__(self) -> None:
        _require_literal(self.schema_version, MODEL_CARD_SCHEMA_VERSION)
        model_id = _require_model_id(self.model_id)
        _require_revision(self.revision)
        _require_literal(self.intended_use, _MODEL_INTENDED_USE[model_id])
        _require_limitations(self.limitations)
        _require_model_card_license(self.license)
        _require_literal(self.redistribution, REDISTRIBUTION_NOT_CLAIMED)
        privacy_training_data = _require_privacy_training_data(self.privacy_training_data)
        _require_consent_receipt_binding(
            privacy_training_data=privacy_training_data,
            model_id=model_id,
            commitment_sha256=self.consent_receipt_commitment_sha256,
            generation=self.consent_receipt_generation,
            purpose=self.consent_receipt_purpose,
        )
        _require_literal(self.model_quality_claim, MODEL_QUALITY_CLAIM_NOT_MADE)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "consent_receipt_commitment_sha256": self.consent_receipt_commitment_sha256,
            "consent_receipt_generation": self.consent_receipt_generation,
            "consent_receipt_purpose": self.consent_receipt_purpose,
            "intended_use": self.intended_use,
            "license": self.license,
            "limitations": list(self.limitations),
            "model_id": self.model_id,
            "model_quality_claim": self.model_quality_claim,
            "privacy_training_data": self.privacy_training_data,
            "redistribution": self.redistribution,
            "revision": self.revision,
            "schema_version": self.schema_version,
        }


@dataclass(frozen=True, slots=True)
class SourceArtifactHash:
    label: str
    sha256: str
    size_bytes: int

    def __post_init__(self) -> None:
        _require_safe_label(self.label)
        _require_digest(self.sha256)
        _require_size(self.size_bytes)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "label": self.label,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True, slots=True)
class ConversionRecord:
    tool_name: str
    tool_version: str
    input_sha256: str
    output_sha256: str

    def __post_init__(self) -> None:
        _require_tool_name(self.tool_name)
        _require_tool_version(self.tool_version)
        _require_digest(self.input_sha256)
        _require_digest(self.output_sha256)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "input_sha256": self.input_sha256,
            "output_sha256": self.output_sha256,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
        }


@dataclass(frozen=True, slots=True)
class LicenseEvidence:
    status: LicenseEvidenceStatus
    spdx_id: str
    license_evidence_sha256: str

    def __post_init__(self) -> None:
        _require_license_evidence_fields(
            status=self.status,
            spdx_id=self.spdx_id,
            license_evidence_sha256=self.license_evidence_sha256,
        )

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "license_evidence_sha256": self.license_evidence_sha256,
            "spdx_id": self.spdx_id,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class OwnerPrivateProvenance:
    schema_version: Literal["tuntun.local-inference-owner-private-provenance.v1"]
    model_id: ModelId
    revision: str
    privacy_scope: Literal["owner_private"]
    source_artifacts: tuple[SourceArtifactHash, ...]
    conversion_records: tuple[ConversionRecord, ...]
    license_evidence: LicenseEvidence

    def __post_init__(self) -> None:
        _require_literal(self.schema_version, OWNER_PRIVATE_PROVENANCE_SCHEMA_VERSION)
        model_id = _require_model_id(self.model_id)
        _require_revision(self.revision)
        _require_literal(self.privacy_scope, OWNER_PRIVATE_SCOPE)
        _require_artifact_hashes(self.source_artifacts, max_count=MAX_SOURCE_ARTIFACTS)
        _require_conversion_records(self.conversion_records)
        if type(self.license_evidence) is not LicenseEvidence:
            raise AssetSchemaError()
        _require_model_license_evidence(model_id=model_id, evidence=self.license_evidence)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "conversion_records": [item.to_json_mapping() for item in self.conversion_records],
            "license_evidence": self.license_evidence.to_json_mapping(),
            "model_id": self.model_id,
            "privacy_scope": self.privacy_scope,
            "revision": self.revision,
            "schema_version": self.schema_version,
            "source_artifacts": [item.to_json_mapping() for item in self.source_artifacts],
        }


@dataclass(frozen=True, slots=True)
class CalibrationEvidenceArtifact:
    label: str
    sha256: str
    size_bytes: int

    def __post_init__(self) -> None:
        _require_safe_label(self.label)
        _require_digest(self.sha256)
        _require_size(self.size_bytes)

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "label": self.label,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True, slots=True)
class CalibrationEvidenceMetadata:
    schema_version: Literal["tuntun.local-inference-calibration-evidence.v1"]
    model_id: ModelId
    revision: str
    calibration_report_sha256: str
    runtime_profile_schema: RuntimeProfileSchema
    runtime_profile_validation: Literal["required_by_bundle_and_model_adapters"]
    evidence_artifacts: tuple[CalibrationEvidenceArtifact, ...]
    quality_evidence_schema: Literal["tuntun.local-inference-quality-evidence.v1"]
    quality_evidence_sha256: str
    evaluation_corpus_sha256: str
    threshold_config_sha256: str
    representative_duration_hours: int
    representative_utterance_count: int
    family_target_utterance_count: int
    family_false_reject_count: int
    false_wake_count: int
    environment_coverage: tuple[str, ...]
    quality_state: QualityState

    def __post_init__(self) -> None:
        _require_literal(self.schema_version, CALIBRATION_EVIDENCE_SCHEMA_VERSION)
        model_id = _require_model_id(self.model_id)
        _require_revision(self.revision)
        _require_digest(self.calibration_report_sha256)
        _require_literal(
            self.runtime_profile_schema,
            _MODEL_RUNTIME_PROFILE_SCHEMA[model_id],
        )
        _require_literal(self.runtime_profile_validation, RUNTIME_PROFILE_VALIDATION)
        _require_evidence_artifacts(
            self.evidence_artifacts,
            calibration_report_sha256=self.calibration_report_sha256,
        )
        _require_literal(self.quality_evidence_schema, QUALITY_EVIDENCE_SCHEMA_VERSION)
        quality_state = _require_quality_state(self.quality_state)
        _require_quality_evidence(
            quality_state=quality_state,
            quality_evidence_sha256=self.quality_evidence_sha256,
            evaluation_corpus_sha256=self.evaluation_corpus_sha256,
            threshold_config_sha256=self.threshold_config_sha256,
            representative_duration_hours=self.representative_duration_hours,
            representative_utterance_count=self.representative_utterance_count,
            family_target_utterance_count=self.family_target_utterance_count,
            family_false_reject_count=self.family_false_reject_count,
            false_wake_count=self.false_wake_count,
            environment_coverage=self.environment_coverage,
        )

    def to_json_mapping(self) -> dict[str, object]:
        return {
            "calibration_report_sha256": self.calibration_report_sha256,
            "environment_coverage": list(self.environment_coverage),
            "evaluation_corpus_sha256": self.evaluation_corpus_sha256,
            "evidence_artifacts": [item.to_json_mapping() for item in self.evidence_artifacts],
            "false_wake_count": self.false_wake_count,
            "family_false_reject_count": self.family_false_reject_count,
            "family_target_utterance_count": self.family_target_utterance_count,
            "model_id": self.model_id,
            "quality_evidence_schema": self.quality_evidence_schema,
            "quality_evidence_sha256": self.quality_evidence_sha256,
            "quality_state": self.quality_state,
            "representative_duration_hours": self.representative_duration_hours,
            "representative_utterance_count": self.representative_utterance_count,
            "revision": self.revision,
            "runtime_profile_schema": self.runtime_profile_schema,
            "runtime_profile_validation": self.runtime_profile_validation,
            "schema_version": self.schema_version,
            "threshold_config_sha256": self.threshold_config_sha256,
        }


def parse_model_card_json(raw: bytes) -> ModelCardMetadata:
    return validate_model_card_metadata(_parse_canonical_json(raw))


def parse_owner_private_provenance_json(raw: bytes) -> OwnerPrivateProvenance:
    return validate_owner_private_provenance(_parse_canonical_json(raw))


def parse_calibration_evidence_json(raw: bytes) -> CalibrationEvidenceMetadata:
    return validate_calibration_evidence_metadata(_parse_canonical_json(raw))


def validate_model_card_metadata(value: object) -> ModelCardMetadata:
    body = _require_mapping(value)
    _require_exact_keys(
        body,
        (
            "consent_receipt_commitment_sha256",
            "consent_receipt_generation",
            "consent_receipt_purpose",
            "intended_use",
            "license",
            "limitations",
            "model_id",
            "model_quality_claim",
            "privacy_training_data",
            "redistribution",
            "revision",
            "schema_version",
        ),
    )
    return ModelCardMetadata(
        schema_version=cast(
            Literal["tuntun.local-inference-model-card.v1"],
            _read_required_string(body, "schema_version"),
        ),
        model_id=cast(ModelId, _read_required_string(body, "model_id")),
        revision=_read_required_string(body, "revision"),
        intended_use=_read_required_string(body, "intended_use"),
        limitations=_read_required_string_sequence(body, "limitations", max_count=MAX_LIMITATIONS),
        license=cast(ModelCardLicense, _read_required_string(body, "license")),
        redistribution=cast(Literal["not_claimed"], _read_required_string(body, "redistribution")),
        privacy_training_data=cast(
            PrivacyTrainingData,
            _read_required_string(body, "privacy_training_data"),
        ),
        consent_receipt_commitment_sha256=_read_required_string(
            body,
            "consent_receipt_commitment_sha256",
        ),
        consent_receipt_generation=_read_required_int(body, "consent_receipt_generation"),
        consent_receipt_purpose=_read_required_string(body, "consent_receipt_purpose"),
        model_quality_claim=cast(
            Literal["not_made"],
            _read_required_string(body, "model_quality_claim"),
        ),
    )


def validate_owner_private_provenance(value: object) -> OwnerPrivateProvenance:
    body = _require_mapping(value)
    _require_exact_keys(
        body,
        (
            "conversion_records",
            "license_evidence",
            "model_id",
            "privacy_scope",
            "revision",
            "schema_version",
            "source_artifacts",
        ),
    )
    return OwnerPrivateProvenance(
        schema_version=cast(
            Literal["tuntun.local-inference-owner-private-provenance.v1"],
            _read_required_string(body, "schema_version"),
        ),
        model_id=cast(ModelId, _read_required_string(body, "model_id")),
        revision=_read_required_string(body, "revision"),
        privacy_scope=cast(
            Literal["owner_private"],
            _read_required_string(body, "privacy_scope"),
        ),
        source_artifacts=tuple(
            _source_artifact_from_mapping(item)
            for item in _read_required_sequence(
                body,
                "source_artifacts",
                max_count=MAX_SOURCE_ARTIFACTS,
            )
        ),
        conversion_records=tuple(
            _conversion_record_from_mapping(item)
            for item in _read_required_sequence(
                body,
                "conversion_records",
                max_count=MAX_CONVERSION_RECORDS,
                allow_empty=True,
            )
        ),
        license_evidence=_license_evidence_from_mapping(
            _read_required_mapping(body, "license_evidence")
        ),
    )


def validate_calibration_evidence_metadata(value: object) -> CalibrationEvidenceMetadata:
    body = _require_mapping(value)
    _require_exact_keys(
        body,
        (
            "calibration_report_sha256",
            "environment_coverage",
            "evaluation_corpus_sha256",
            "evidence_artifacts",
            "false_wake_count",
            "family_false_reject_count",
            "family_target_utterance_count",
            "model_id",
            "quality_evidence_schema",
            "quality_evidence_sha256",
            "quality_state",
            "representative_duration_hours",
            "representative_utterance_count",
            "revision",
            "runtime_profile_schema",
            "runtime_profile_validation",
            "schema_version",
            "threshold_config_sha256",
        ),
    )
    return CalibrationEvidenceMetadata(
        schema_version=cast(
            Literal["tuntun.local-inference-calibration-evidence.v1"],
            _read_required_string(body, "schema_version"),
        ),
        model_id=cast(ModelId, _read_required_string(body, "model_id")),
        revision=_read_required_string(body, "revision"),
        calibration_report_sha256=_read_required_string(body, "calibration_report_sha256"),
        runtime_profile_schema=cast(
            RuntimeProfileSchema,
            _read_required_string(body, "runtime_profile_schema"),
        ),
        runtime_profile_validation=cast(
            Literal["required_by_bundle_and_model_adapters"],
            _read_required_string(body, "runtime_profile_validation"),
        ),
        evidence_artifacts=tuple(
            _calibration_evidence_artifact_from_mapping(item)
            for item in _read_required_sequence(
                body,
                "evidence_artifacts",
                max_count=MAX_EVIDENCE_ARTIFACTS,
            )
        ),
        quality_evidence_schema=cast(
            Literal["tuntun.local-inference-quality-evidence.v1"],
            _read_required_string(body, "quality_evidence_schema"),
        ),
        quality_evidence_sha256=_read_required_string(body, "quality_evidence_sha256"),
        evaluation_corpus_sha256=_read_required_string(body, "evaluation_corpus_sha256"),
        threshold_config_sha256=_read_required_string(body, "threshold_config_sha256"),
        representative_duration_hours=_read_required_int(body, "representative_duration_hours"),
        representative_utterance_count=_read_required_int(body, "representative_utterance_count"),
        family_target_utterance_count=_read_required_int(
            body,
            "family_target_utterance_count",
        ),
        family_false_reject_count=_read_required_int(body, "family_false_reject_count"),
        false_wake_count=_read_required_int(body, "false_wake_count"),
        environment_coverage=_read_required_string_sequence(
            body,
            "environment_coverage",
            max_count=len(_ENVIRONMENT_COVERAGE_CLASSES),
            allow_empty=True,
        ),
        quality_state=cast(QualityState, _read_required_string(body, "quality_state")),
    )


def _source_artifact_from_mapping(value: object) -> SourceArtifactHash:
    body = _require_mapping(value)
    _require_exact_keys(body, ("label", "sha256", "size_bytes"))
    return SourceArtifactHash(
        label=_read_required_string(body, "label"),
        sha256=_read_required_string(body, "sha256"),
        size_bytes=_read_required_int(body, "size_bytes"),
    )


def _conversion_record_from_mapping(value: object) -> ConversionRecord:
    body = _require_mapping(value)
    _require_exact_keys(body, ("input_sha256", "output_sha256", "tool_name", "tool_version"))
    return ConversionRecord(
        tool_name=_read_required_string(body, "tool_name"),
        tool_version=_read_required_string(body, "tool_version"),
        input_sha256=_read_required_string(body, "input_sha256"),
        output_sha256=_read_required_string(body, "output_sha256"),
    )


def _license_evidence_from_mapping(body: dict[str, object]) -> LicenseEvidence:
    _require_exact_keys(body, ("license_evidence_sha256", "spdx_id", "status"))
    return LicenseEvidence(
        status=cast(LicenseEvidenceStatus, _read_required_string(body, "status")),
        spdx_id=_read_required_string(body, "spdx_id"),
        license_evidence_sha256=_read_required_string(body, "license_evidence_sha256"),
    )


def _calibration_evidence_artifact_from_mapping(value: object) -> CalibrationEvidenceArtifact:
    body = _require_mapping(value)
    _require_exact_keys(body, ("label", "sha256", "size_bytes"))
    return CalibrationEvidenceArtifact(
        label=_read_required_string(body, "label"),
        sha256=_read_required_string(body, "sha256"),
        size_bytes=_read_required_int(body, "size_bytes"),
    )


def _parse_canonical_json(raw: bytes) -> object:
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_ASSET_JSON_BYTES:
        raise AssetSchemaError()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise AssetSchemaError() from None

    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, item in pairs:
            _require_text(key)
            if key in result:
                raise AssetSchemaError()
            result[key] = item
        return result

    try:
        value = json.loads(text, object_pairs_hook=reject_duplicates)
    except AssetSchemaError:
        raise
    except (json.JSONDecodeError, RecursionError, UnicodeDecodeError):
        raise AssetSchemaError() from None
    _require_depth(value)
    if _canonical_json_bytes(value) != raw:
        raise AssetSchemaError()
    return value


def _canonical_json_bytes(value: object) -> bytes:
    try:
        return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeEncodeError):
        raise AssetSchemaError() from None


def _require_depth(value: object, *, current: int = 1) -> None:
    if current > MAX_JSON_DEPTH:
        raise AssetSchemaError()
    if type(value) is dict:
        for key, item in cast(dict[object, object], value).items():
            if type(key) is not str:
                raise AssetSchemaError()
            _require_text(key)
            _require_depth(item, current=current + 1)
        return
    if type(value) is list:
        for item in cast(list[object], value):
            _require_depth(item, current=current + 1)
        return
    if type(value) is str:
        _require_text(value, max_bytes=MAX_ASSET_STRING_BYTES)
        return
    if type(value) in {int, float, bool} or value is None:
        return
    raise AssetSchemaError()


def _require_mapping(value: object) -> dict[str, object]:
    _require_depth(value)
    if type(value) is not dict:
        raise AssetSchemaError()
    return cast(dict[str, object], value)


def _read_required_mapping(body: dict[str, object], key: str) -> dict[str, object]:
    return _require_mapping(_read_required(body, key))


def _require_exact_keys(body: dict[str, object], keys: tuple[str, ...]) -> None:
    if len(body) != len(keys):
        raise AssetSchemaError()
    for key in body:
        if type(key) is not str:
            raise AssetSchemaError()
        _require_text(key)
    if set(body) != set(keys):
        raise AssetSchemaError()


def _read_required(body: dict[str, object], key: str) -> object:
    if key not in body:
        raise AssetSchemaError()
    return body[key]


def _read_required_string(body: dict[str, object], key: str, *, max_len: int = 256) -> str:
    value = _read_required(body, key)
    return _require_text(value, max_bytes=max_len)


def _read_required_int(body: dict[str, object], key: str) -> int:
    value = _read_required(body, key)
    if type(value) is not int:
        raise AssetSchemaError()
    return value


def _read_required_sequence(
    body: dict[str, object],
    key: str,
    *,
    max_count: int,
    allow_empty: bool = False,
) -> tuple[object, ...]:
    value = _read_required(body, key)
    if type(value) is not list:
        raise AssetSchemaError()
    values = tuple(cast(list[object], value))
    if len(values) > max_count or (not allow_empty and len(values) < 1):
        raise AssetSchemaError()
    return values


def _read_required_string_sequence(
    body: dict[str, object],
    key: str,
    *,
    max_count: int,
    allow_empty: bool = False,
) -> tuple[str, ...]:
    values = _read_required_sequence(
        body,
        key,
        max_count=max_count,
        allow_empty=allow_empty,
    )
    strings: list[str] = []
    for value in values:
        strings.append(_require_text(value, max_bytes=160))
    return tuple(strings)


def _require_text(value: object, *, max_bytes: int = MAX_ASSET_STRING_BYTES) -> str:
    if type(value) is not str or not value:
        raise AssetSchemaError()
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError:
        raise AssetSchemaError() from None
    if len(encoded) > max_bytes:
        raise AssetSchemaError()
    return value


def _require_literal(value: object, expected: object) -> None:
    if type(expected) is str:
        _require_text(value)
    if value != expected or type(value) is not type(expected):
        raise AssetSchemaError()


def _require_model_id(value: object) -> ModelId:
    text = _require_text(value)
    if text not in _MODEL_IDS:
        raise AssetSchemaError()
    return cast(ModelId, text)


def _require_revision(value: object) -> str:
    text = _require_text(value)
    if _REVISION.fullmatch(text) is None:
        raise AssetSchemaError()
    return text


def _require_digest(value: object) -> str:
    text = _require_text(value)
    if _DIGEST.fullmatch(text) is None:
        raise AssetSchemaError()
    return text


def _require_digest_or_not_applicable(value: object) -> str:
    text = _require_text(value)
    if text == NOT_APPLICABLE:
        return text
    return _require_digest(text)


def _require_model_card_license(value: object) -> ModelCardLicense:
    text = _require_text(value)
    if text not in _ALLOWED_MODEL_CARD_LICENSES:
        raise AssetSchemaError()
    return cast(ModelCardLicense, text)


def _require_privacy_training_data(value: object) -> PrivacyTrainingData:
    text = _require_text(value)
    if text not in _ALLOWED_PRIVACY_TRAINING_DATA:
        raise AssetSchemaError()
    return cast(PrivacyTrainingData, text)


def _require_consent_receipt_binding(
    *,
    privacy_training_data: PrivacyTrainingData,
    model_id: ModelId,
    commitment_sha256: object,
    generation: object,
    purpose: object,
) -> None:
    if type(generation) is not int or not 0 <= generation <= MAX_SAFE_INTEGER:
        raise AssetSchemaError()
    purpose_text = _require_text(purpose)
    commitment_text = _require_text(commitment_sha256)
    if privacy_training_data == SYNTHETIC_OR_PUBLIC_ONLY:
        if commitment_text != NOT_APPLICABLE or generation != 0 or purpose_text != NOT_APPLICABLE:
            raise AssetSchemaError()
        return
    _require_digest(commitment_text)
    if generation < 1 or purpose_text != f"{model_id}:local-inference-training-consent.v1":
        raise AssetSchemaError()


def _require_limitations(value: object) -> tuple[str, ...]:
    if type(value) is not tuple or not 1 <= len(value) <= MAX_LIMITATIONS:
        raise AssetSchemaError()
    checked: list[str] = []
    for item in value:
        text = _require_text(item, max_bytes=160)
        if text not in _ALLOWED_LIMITATIONS:
            raise AssetSchemaError()
        checked.append(text)
    if len(set(checked)) != len(checked):
        raise AssetSchemaError()
    return tuple(checked)


def _require_safe_label(value: object) -> str:
    text = _require_text(value, max_bytes=64)
    if _SAFE_LABEL.fullmatch(text) is None:
        raise AssetSchemaError()
    return text


def _require_tool_name(value: object) -> str:
    text = _require_text(value)
    if text not in _ALLOWED_TOOLS:
        raise AssetSchemaError()
    return text


def _require_tool_version(value: object) -> str:
    text = _require_text(value, max_bytes=32)
    if _TOOL_VERSION.fullmatch(text) is None:
        raise AssetSchemaError()
    return text


def _require_size(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_ARTIFACT_SIZE_BYTES:
        raise AssetSchemaError()
    return value


def _require_non_negative_count(value: object, *, max_count: int) -> int:
    if type(value) is not int or not 0 <= value <= max_count:
        raise AssetSchemaError()
    return value


def _require_artifact_hashes(
    artifacts: tuple[SourceArtifactHash, ...],
    *,
    max_count: int,
) -> None:
    if type(artifacts) is not tuple or not 1 <= len(artifacts) <= max_count:
        raise AssetSchemaError()
    labels: list[str] = []
    digests: list[str] = []
    for item in artifacts:
        if type(item) is not SourceArtifactHash:
            raise AssetSchemaError()
        labels.append(item.label)
        digests.append(item.sha256)
    if len(set(labels)) != len(labels) or len(set(digests)) != len(digests):
        raise AssetSchemaError()


def _require_conversion_records(records: tuple[ConversionRecord, ...]) -> None:
    if type(records) is not tuple or len(records) > MAX_CONVERSION_RECORDS:
        raise AssetSchemaError()
    identities: list[tuple[str, str, str, str]] = []
    for item in records:
        if type(item) is not ConversionRecord:
            raise AssetSchemaError()
        identities.append(
            (item.tool_name, item.tool_version, item.input_sha256, item.output_sha256)
        )
    if len(set(identities)) != len(identities):
        raise AssetSchemaError()


def _require_license_evidence_fields(
    *,
    status: object,
    spdx_id: object,
    license_evidence_sha256: object,
) -> None:
    status_text = _require_text(status)
    spdx_text = _require_text(spdx_id)
    evidence_text = _require_text(license_evidence_sha256)
    if status_text == "source_license_digest_bound":
        if spdx_text not in _SOURCE_LICENSE_SPDX:
            raise AssetSchemaError()
        _require_digest(evidence_text)
        return
    if status_text in _OWNER_PRIVATE_LICENSE_STATUSES:
        if spdx_text != "NOASSERTION" or evidence_text != NOT_APPLICABLE:
            raise AssetSchemaError()
        return
    raise AssetSchemaError()


def _require_model_license_evidence(*, model_id: ModelId, evidence: LicenseEvidence) -> None:
    if (
        model_id in {HELLO_TUNTUN_MODEL_ID, STOP_TUNTUN_MODEL_ID}
        and evidence.status == "source_license_digest_bound"
    ):
        raise AssetSchemaError()


def _require_evidence_artifacts(
    artifacts: tuple[CalibrationEvidenceArtifact, ...],
    *,
    calibration_report_sha256: str,
) -> None:
    if type(artifacts) is not tuple or not 1 <= len(artifacts) <= MAX_EVIDENCE_ARTIFACTS:
        raise AssetSchemaError()
    labels: list[str] = []
    for item in artifacts:
        if type(item) is not CalibrationEvidenceArtifact:
            raise AssetSchemaError()
        labels.append(item.label)
    if len(set(labels)) != len(labels):
        raise AssetSchemaError()
    calibration_reports = tuple(
        item.sha256 for item in artifacts if item.label == "calibration-report"
    )
    if len(calibration_reports) != 1 or calibration_reports[0] != calibration_report_sha256:
        raise AssetSchemaError()


def _require_quality_state(value: object) -> QualityState:
    text = _require_text(value)
    if text not in _QUALITY_STATES:
        raise AssetSchemaError()
    return cast(QualityState, text)


def _require_quality_evidence(
    *,
    quality_state: QualityState,
    quality_evidence_sha256: object,
    evaluation_corpus_sha256: object,
    threshold_config_sha256: object,
    representative_duration_hours: object,
    representative_utterance_count: object,
    family_target_utterance_count: object,
    family_false_reject_count: object,
    false_wake_count: object,
    environment_coverage: object,
) -> None:
    quality_digest = _require_digest_or_not_applicable(quality_evidence_sha256)
    corpus_digest = _require_digest_or_not_applicable(evaluation_corpus_sha256)
    threshold_digest = _require_digest_or_not_applicable(threshold_config_sha256)
    duration_hours = _require_non_negative_count(
        representative_duration_hours,
        max_count=MAX_REPRESENTATIVE_HOURS,
    )
    representative_count = _require_non_negative_count(
        representative_utterance_count,
        max_count=MAX_REPRESENTATIVE_UTTERANCES,
    )
    family_target_count = _require_non_negative_count(
        family_target_utterance_count,
        max_count=MAX_REPRESENTATIVE_UTTERANCES,
    )
    false_reject_count = _require_non_negative_count(
        family_false_reject_count,
        max_count=MAX_REPRESENTATIVE_UTTERANCES,
    )
    wake_count = _require_non_negative_count(false_wake_count, max_count=MAX_FALSE_WAKE_COUNT)
    coverage = _require_environment_coverage(environment_coverage)
    if quality_state == "not_evaluated":
        if (
            quality_digest != NOT_APPLICABLE
            or corpus_digest != NOT_APPLICABLE
            or threshold_digest != NOT_APPLICABLE
            or duration_hours != 0
            or representative_count != 0
            or family_target_count != 0
            or false_reject_count != 0
            or wake_count != 0
            or coverage
        ):
            raise AssetSchemaError()
        return
    if (
        quality_digest == NOT_APPLICABLE
        or corpus_digest == NOT_APPLICABLE
        or threshold_digest == NOT_APPLICABLE
        or duration_hours < 1
        or representative_count < 1
        or family_target_count < 1
        or false_reject_count > family_target_count
        or representative_count < family_target_count
        or not coverage
    ):
        raise AssetSchemaError()
    if quality_state == "accepted_for_owner_private_poc" and (
        duration_hours < 8
        or false_reject_count * 100 > family_target_count * 5
        or wake_count * 8 > duration_hours
        or not _ACCEPTED_REQUIRED_ENVIRONMENT_COVERAGE.issubset(set(coverage))
    ):
        raise AssetSchemaError()


def _require_environment_coverage(value: object) -> tuple[str, ...]:
    if type(value) is not tuple:
        raise AssetSchemaError()
    coverage: list[str] = []
    for item in value:
        text = _require_text(item)
        if text not in _ENVIRONMENT_COVERAGE_CLASSES:
            raise AssetSchemaError()
        coverage.append(text)
    if len(set(coverage)) != len(coverage):
        raise AssetSchemaError()
    return tuple(coverage)


__all__ = [
    "AssetSchemaError",
    "CalibrationEvidenceArtifact",
    "CalibrationEvidenceMetadata",
    "ConversionRecord",
    "LicenseEvidence",
    "ModelCardMetadata",
    "OwnerPrivateProvenance",
    "SourceArtifactHash",
    "parse_calibration_evidence_json",
    "parse_model_card_json",
    "parse_owner_private_provenance_json",
    "validate_calibration_evidence_metadata",
    "validate_model_card_metadata",
    "validate_owner_private_provenance",
]
