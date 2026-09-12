"""Fail-closed physical Phase 1 POC harness interfaces.

This module intentionally contains only content-free observations and assembly
logic. The real hardware collector is a future trusted adapter; importing this
module never opens devices, sockets, Keychain, or installed runtime state.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated, Literal, Protocol

from pydantic import Field, ValidationError, model_validator
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, ContractModel, canonical_bytes
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocEvidenceV1,
    Phase1PocFaultOutcomeV1,
    Phase1PocProviderAttemptRecordV1,
    Phase1PocProviderEvidenceV1,
    Phase1PocResourceEvidenceV1,
    Phase1PocRetentionEvidenceV1,
    Phase1PocSafetyRecordV1,
    Phase1PocSimulatedTurnRecordV1,
    Phase1PocTurnRecordV1,
)

type LanguageKey = Literal["english", "hindi", "hinglish"]
type SafetyKind = Literal["stop", "privacy"]
type ProviderDisposition = Literal["settled", "released", "unreconciled"]
type OwnerDecision = Literal["keep", "rework", "stop"]

_PCM16_MONO_SAMPLE_RATE_HZ = 16_000
_PCM16_SAMPLE_WIDTH_BYTES = 2


class Phase1PocHardwareHarnessError(PermissionError):
    """Content-free rejection for unsafe or incomplete physical harness inputs."""


@dataclass(frozen=True, slots=True)
class Phase1PocEvidenceBindings:
    source_commit: str
    a05_evidence_sha256: str
    capability_report_sha256: str
    commissioning_state_sha256: str
    runtime_inventory_sha256: str
    wake_model_receipt_sha256: str
    stop_model_receipt_sha256: str
    vad_model_receipt_sha256: str


@dataclass(frozen=True, slots=True)
class Phase1PocAudioShapeObservation:
    sample_rate_hz: int
    channel_count: int
    sample_width_bytes: int
    observed_frame_count: int
    dropped_frame_count: int
    discontinuity_count: int
    non_monotonic_timestamp_count: int


@dataclass(frozen=True, slots=True)
class Phase1PocTurnObservation:
    trial_index: int
    language: LanguageKey
    completed: bool
    language_matched: bool
    wake_ack_ms: int
    first_audio_ms: int | None
    duplicate_request_count: int
    duplicate_speech_count: int
    late_playback_count: int
    continued_after_cancellation_count: int
    unbounded_task_count: int
    unbounded_queue_count: int


@dataclass(frozen=True, slots=True)
class Phase1PocSimulatedTurnObservation:
    trial_index: int
    duplicate_request_count: int
    duplicate_speech_count: int
    late_playback_count: int
    continued_after_cancellation_count: int
    unbounded_task_count: int
    unbounded_queue_count: int


@dataclass(frozen=True, slots=True)
class Phase1PocSafetyObservation:
    trial_index: int
    kind: SafetyKind
    latency_ms: int
    new_outbound_media_blocked: bool
    capture_stopped: bool
    playback_stopped: bool
    motion_stopped: bool
    owned_buffers_cleared: bool
    acknowledged: bool


@dataclass(frozen=True, slots=True)
class Phase1PocProviderAttemptObservation:
    attempt_index: int
    reservation_sha256: str
    disposition: ProviderDisposition
    provider_receipt_sha256: str | None
    reserved_cost_micro_sgd: int
    charged_cost_micro_sgd: int
    retry_count: int
    redirect_count: int
    route_reviewed: bool


@dataclass(frozen=True, slots=True)
class Phase1PocHardwareObservations:
    audio_shape: Phase1PocAudioShapeObservation
    turn_records: tuple[Phase1PocTurnObservation, ...]
    simulated_turn_records: tuple[Phase1PocSimulatedTurnObservation, ...]
    safety_records: tuple[Phase1PocSafetyObservation, ...]
    provider_attempts: tuple[Phase1PocProviderAttemptObservation, ...]
    retention_counts: Mapping[str, int]
    resource_counts: Mapping[str, int]
    fault_outcomes: Mapping[str, Mapping[str, bool]]
    owner_decision: OwnerDecision


class Phase1PocHardwareCollector(Protocol):
    """Trusted future adapter that performs attended hardware collection."""

    def collect(self) -> Phase1PocHardwareObservations:
        """Collect content-free physical observations or raise fail-closed."""


class Phase1PocAudioShapeRecordV1(ContractModel):
    sample_rate_hz: Literal[16_000]
    channel_count: Literal[1]
    sample_width_bytes: Literal[2]
    observed_frame_count: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    dropped_frame_count: Literal[0]
    discontinuity_count: Literal[0]
    non_monotonic_timestamp_count: Literal[0]


class Phase1PocRunJournalV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-run-journal.v1"]
    trust_state: Literal["owner-private-untrusted"]
    production_emitter_status: Literal["missing-production-emitter-seam"]
    audio_shape: Phase1PocAudioShapeRecordV1
    turn_records: Annotated[
        tuple[Phase1PocTurnRecordV1, ...],
        Field(min_length=30, max_length=30),
    ]
    simulated_turn_records: Annotated[
        tuple[Phase1PocSimulatedTurnRecordV1, ...],
        Field(min_length=50, max_length=50),
    ]
    safety_records: Annotated[
        tuple[Phase1PocSafetyRecordV1, ...],
        Field(min_length=20, max_length=20),
    ]
    fault_outcomes: Annotated[
        tuple[Phase1PocFaultOutcomeV1, ...],
        Field(min_length=len(PHASE1_POC_FAULT_KINDS), max_length=len(PHASE1_POC_FAULT_KINDS)),
    ]
    provider_attempts: Annotated[
        tuple[Phase1PocProviderAttemptRecordV1, ...],
        Field(min_length=1, max_length=256),
    ]


class Phase1PocCollectorReportV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-collector-report.v1"]
    run_journal_sha256: Annotated[
        str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    ]
    trust_state: Literal["owner-private-untrusted"]
    production_emitter_status: Literal["missing-production-emitter-seam"]
    retention: Phase1PocRetentionEvidenceV1
    resources: Phase1PocResourceEvidenceV1
    owner_decision: OwnerDecision


class Phase1PocUntrustedEvidenceEnvelopeV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-untrusted-evidence-envelope.v1"]
    trust_state: Literal["owner-private-untrusted"]
    production_emitter_status: Literal["missing-production-emitter-seam"]
    phase1_poc_evidence_sha256: Annotated[
        str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    ]
    evidence: Phase1PocEvidenceV1

    @model_validator(mode="after")
    def evidence_hash_matches_payload(self) -> Phase1PocUntrustedEvidenceEnvelopeV1:
        if self.phase1_poc_evidence_sha256 != sha256(canonical_bytes(self.evidence)).hexdigest():
            raise ValueError("untrusted envelope evidence hash mismatch")
        return self


def observations_from_phase1_poc_journal_report(
    journal: Phase1PocRunJournalV1,
    report: Phase1PocCollectorReportV1,
    *,
    run_journal_sha256: str,
) -> Phase1PocHardwareObservations:
    try:
        if report.run_journal_sha256 != run_journal_sha256:
            raise ValueError
        return Phase1PocHardwareObservations(
            audio_shape=Phase1PocAudioShapeObservation(
                sample_rate_hz=journal.audio_shape.sample_rate_hz,
                channel_count=journal.audio_shape.channel_count,
                sample_width_bytes=journal.audio_shape.sample_width_bytes,
                observed_frame_count=journal.audio_shape.observed_frame_count,
                dropped_frame_count=journal.audio_shape.dropped_frame_count,
                discontinuity_count=journal.audio_shape.discontinuity_count,
                non_monotonic_timestamp_count=journal.audio_shape.non_monotonic_timestamp_count,
            ),
            turn_records=tuple(
                Phase1PocTurnObservation(
                    trial_index=record.trial_index,
                    language=record.language,
                    completed=record.completed,
                    language_matched=record.language_matched,
                    wake_ack_ms=record.wake_ack_ms,
                    first_audio_ms=record.first_audio_ms,
                    duplicate_request_count=record.duplicate_request_count,
                    duplicate_speech_count=record.duplicate_speech_count,
                    late_playback_count=record.late_playback_count,
                    continued_after_cancellation_count=record.continued_after_cancellation_count,
                    unbounded_task_count=record.unbounded_task_count,
                    unbounded_queue_count=record.unbounded_queue_count,
                )
                for record in journal.turn_records
            ),
            simulated_turn_records=tuple(
                Phase1PocSimulatedTurnObservation(
                    trial_index=record.trial_index,
                    duplicate_request_count=record.duplicate_request_count,
                    duplicate_speech_count=record.duplicate_speech_count,
                    late_playback_count=record.late_playback_count,
                    continued_after_cancellation_count=record.continued_after_cancellation_count,
                    unbounded_task_count=record.unbounded_task_count,
                    unbounded_queue_count=record.unbounded_queue_count,
                )
                for record in journal.simulated_turn_records
            ),
            safety_records=tuple(
                Phase1PocSafetyObservation(
                    trial_index=record.trial_index,
                    kind=record.kind,
                    latency_ms=record.latency_ms,
                    new_outbound_media_blocked=record.new_outbound_media_blocked,
                    capture_stopped=record.capture_stopped,
                    playback_stopped=record.playback_stopped,
                    motion_stopped=record.motion_stopped,
                    owned_buffers_cleared=record.owned_buffers_cleared,
                    acknowledged=record.acknowledged,
                )
                for record in journal.safety_records
            ),
            provider_attempts=tuple(
                Phase1PocProviderAttemptObservation(
                    attempt_index=record.attempt_index,
                    reservation_sha256=record.reservation_sha256,
                    disposition=record.disposition,
                    provider_receipt_sha256=record.provider_receipt_sha256,
                    reserved_cost_micro_sgd=record.reserved_cost_micro_sgd,
                    charged_cost_micro_sgd=record.charged_cost_micro_sgd,
                    retry_count=record.retry_count,
                    redirect_count=record.redirect_count,
                    route_reviewed=record.route_reviewed,
                )
                for record in journal.provider_attempts
            ),
            retention_counts=report.retention.model_dump(mode="python"),
            resource_counts=report.resources.model_dump(mode="python"),
            fault_outcomes={
                record.kind: {
                    "safe_local_error": record.safe_local_error,
                    "no_unbounded_retry": record.no_unbounded_retry,
                    "no_duplicate_speech": record.no_duplicate_speech,
                    "no_stale_continuation": record.no_stale_continuation,
                    "budget_reconciled": record.budget_reconciled,
                }
                for record in journal.fault_outcomes
            },
            owner_decision=report.owner_decision,
        )
    except (TypeError, ValueError, ValidationError):
        raise Phase1PocHardwareHarnessError("phase1-poc-owner-private-input-rejected") from None


def build_phase1_poc_evidence(
    bindings: Phase1PocEvidenceBindings,
    observations: Phase1PocHardwareObservations,
) -> Phase1PocEvidenceV1:
    _require_audio_shape(observations.audio_shape)
    try:
        provider_attempts = tuple(
            Phase1PocProviderAttemptRecordV1(
                attempt_index=record.attempt_index,
                reservation_sha256=record.reservation_sha256,
                disposition=record.disposition,
                provider_receipt_sha256=record.provider_receipt_sha256,
                reserved_cost_micro_sgd=record.reserved_cost_micro_sgd,
                charged_cost_micro_sgd=record.charged_cost_micro_sgd,
                retry_count=record.retry_count,
                redirect_count=record.redirect_count,
                route_reviewed=record.route_reviewed,
            )
            for record in observations.provider_attempts
        )
        provider = _provider_evidence(provider_attempts)
        return Phase1PocEvidenceV1(
            schema_version="tuntun.phase1-poc-evidence.v1",
            source_commit=bindings.source_commit,
            a05_evidence_sha256=bindings.a05_evidence_sha256,
            capability_report_sha256=bindings.capability_report_sha256,
            commissioning_state_sha256=bindings.commissioning_state_sha256,
            runtime_inventory_sha256=bindings.runtime_inventory_sha256,
            wake_model_receipt_sha256=bindings.wake_model_receipt_sha256,
            stop_model_receipt_sha256=bindings.stop_model_receipt_sha256,
            vad_model_receipt_sha256=bindings.vad_model_receipt_sha256,
            turn_records=tuple(_turn_record(record) for record in observations.turn_records),
            simulated_turn_records=tuple(
                _simulated_turn_record(record) for record in observations.simulated_turn_records
            ),
            safety_records=tuple(_safety_record(record) for record in observations.safety_records),
            fault_outcomes=_fault_outcomes(observations.fault_outcomes),
            provider=provider,
            retention=_retention_evidence(observations.retention_counts),
            resources=_resource_evidence(observations.resource_counts),
            owner_decision=observations.owner_decision,
        )
    except (KeyError, TypeError, ValueError, ValidationError):
        raise Phase1PocHardwareHarnessError("phase1-poc-observations-rejected") from None


def canonical_phase1_poc_evidence(
    bindings: Phase1PocEvidenceBindings,
    observations: Phase1PocHardwareObservations,
) -> bytes:
    return canonical_bytes(build_phase1_poc_evidence(bindings, observations))


def build_phase1_poc_untrusted_evidence_envelope(
    bindings: Phase1PocEvidenceBindings,
    observations: Phase1PocHardwareObservations,
) -> Phase1PocUntrustedEvidenceEnvelopeV1:
    evidence = build_phase1_poc_evidence(bindings, observations)
    evidence_sha256 = sha256(canonical_bytes(evidence)).hexdigest()
    return Phase1PocUntrustedEvidenceEnvelopeV1(
        schema_version="tuntun.phase1-poc-untrusted-evidence-envelope.v1",
        trust_state="owner-private-untrusted",
        production_emitter_status="missing-production-emitter-seam",
        phase1_poc_evidence_sha256=evidence_sha256,
        evidence=evidence,
    )


def canonical_phase1_poc_untrusted_evidence_envelope(
    bindings: Phase1PocEvidenceBindings,
    observations: Phase1PocHardwareObservations,
) -> bytes:
    return canonical_bytes(build_phase1_poc_untrusted_evidence_envelope(bindings, observations))


def _require_audio_shape(observation: Phase1PocAudioShapeObservation) -> None:
    if (
        type(observation.sample_rate_hz) is not int
        or observation.sample_rate_hz != _PCM16_MONO_SAMPLE_RATE_HZ
        or type(observation.channel_count) is not int
        or observation.channel_count != 1
        or type(observation.sample_width_bytes) is not int
        or observation.sample_width_bytes != _PCM16_SAMPLE_WIDTH_BYTES
        or not _is_non_negative_int(observation.observed_frame_count)
        or observation.observed_frame_count == 0
        or observation.observed_frame_count > JCS_MAX_SAFE_INTEGER
        or not _is_zero_int(observation.dropped_frame_count)
        or not _is_zero_int(observation.discontinuity_count)
        or not _is_zero_int(observation.non_monotonic_timestamp_count)
    ):
        raise Phase1PocHardwareHarnessError("phase1-poc-audio-shape-rejected")


def _turn_record(record: Phase1PocTurnObservation) -> Phase1PocTurnRecordV1:
    return Phase1PocTurnRecordV1(
        trial_index=record.trial_index,
        language=record.language,
        completed=record.completed,
        language_matched=record.language_matched,
        wake_ack_ms=record.wake_ack_ms,
        first_audio_ms=record.first_audio_ms,
        duplicate_request_count=record.duplicate_request_count,
        duplicate_speech_count=record.duplicate_speech_count,
        late_playback_count=record.late_playback_count,
        continued_after_cancellation_count=record.continued_after_cancellation_count,
        unbounded_task_count=record.unbounded_task_count,
        unbounded_queue_count=record.unbounded_queue_count,
    )


def _simulated_turn_record(
    record: Phase1PocSimulatedTurnObservation,
) -> Phase1PocSimulatedTurnRecordV1:
    return Phase1PocSimulatedTurnRecordV1(
        trial_index=record.trial_index,
        duplicate_request_count=record.duplicate_request_count,
        duplicate_speech_count=record.duplicate_speech_count,
        late_playback_count=record.late_playback_count,
        continued_after_cancellation_count=record.continued_after_cancellation_count,
        unbounded_task_count=record.unbounded_task_count,
        unbounded_queue_count=record.unbounded_queue_count,
    )


def _safety_record(record: Phase1PocSafetyObservation) -> Phase1PocSafetyRecordV1:
    return Phase1PocSafetyRecordV1(
        trial_index=record.trial_index,
        kind=record.kind,
        latency_ms=record.latency_ms,
        new_outbound_media_blocked=record.new_outbound_media_blocked,
        capture_stopped=record.capture_stopped,
        playback_stopped=record.playback_stopped,
        motion_stopped=record.motion_stopped,
        owned_buffers_cleared=record.owned_buffers_cleared,
        acknowledged=record.acknowledged,
    )


def _fault_outcomes(
    raw_outcomes: Mapping[str, Mapping[str, bool]],
) -> tuple[Phase1PocFaultOutcomeV1, ...]:
    return tuple(
        Phase1PocFaultOutcomeV1(
            kind=kind,
            safe_local_error=_mapping_bool(raw_outcomes[kind], "safe_local_error"),
            no_unbounded_retry=_mapping_bool(raw_outcomes[kind], "no_unbounded_retry"),
            no_duplicate_speech=_mapping_bool(raw_outcomes[kind], "no_duplicate_speech"),
            no_stale_continuation=_mapping_bool(raw_outcomes[kind], "no_stale_continuation"),
            budget_reconciled=_mapping_bool(raw_outcomes[kind], "budget_reconciled"),
        )
        for kind in PHASE1_POC_FAULT_KINDS
    )


def _provider_evidence(
    records: tuple[Phase1PocProviderAttemptRecordV1, ...],
) -> Phase1PocProviderEvidenceV1:
    receipt_count = sum(record.provider_receipt_sha256 is not None for record in records)
    return Phase1PocProviderEvidenceV1(
        attempt_records=records,
        real_provider_receipt_count=receipt_count,
        reserved_attempt_count=len(records),
        settled_attempt_count=sum(record.disposition == "settled" for record in records),
        released_attempt_count=sum(record.disposition == "released" for record in records),
        unreconciled_attempt_count=sum(record.disposition == "unreconciled" for record in records),
        retry_count=sum(record.retry_count for record in records),
        redirect_count=sum(record.redirect_count for record in records),
        unreviewed_route_count=sum(not record.route_reviewed for record in records),
        total_cost_micro_sgd=sum(record.charged_cost_micro_sgd for record in records),
    )


def _retention_evidence(counts: Mapping[str, int]) -> Phase1PocRetentionEvidenceV1:
    return Phase1PocRetentionEvidenceV1(
        prewake_cloud_byte_count=_mapping_int(counts, "prewake_cloud_byte_count"),
        retained_raw_audio_count=_mapping_int(counts, "retained_raw_audio_count"),
        retained_transcript_count=_mapping_int(counts, "retained_transcript_count"),
        retained_prompt_count=_mapping_int(counts, "retained_prompt_count"),
        retained_answer_count=_mapping_int(counts, "retained_answer_count"),
        retained_provider_body_count=_mapping_int(counts, "retained_provider_body_count"),
        sentinel_finding_count=_mapping_int(counts, "sentinel_finding_count"),
    )


def _resource_evidence(counts: Mapping[str, int]) -> Phase1PocResourceEvidenceV1:
    return Phase1PocResourceEvidenceV1(
        orphan_task_count=_mapping_int(counts, "orphan_task_count"),
        file_descriptor_growth_count=_mapping_int(counts, "file_descriptor_growth_count"),
        queue_growth_count=_mapping_int(counts, "queue_growth_count"),
    )


def _mapping_int(values: Mapping[str, int], key: str) -> int:
    value = values[key]
    if type(value) is not int:
        raise TypeError
    return value


def _mapping_bool(values: Mapping[str, bool], key: str) -> bool:
    value = values[key]
    if type(value) is not bool:
        raise TypeError
    return value


def _is_non_negative_int(value: object) -> bool:
    return type(value) is int and value >= 0


def _is_zero_int(value: object) -> bool:
    return type(value) is int and value == 0


__all__ = [
    "LanguageKey",
    "OwnerDecision",
    "Phase1PocAudioShapeObservation",
    "Phase1PocAudioShapeRecordV1",
    "Phase1PocCollectorReportV1",
    "Phase1PocEvidenceBindings",
    "Phase1PocHardwareCollector",
    "Phase1PocHardwareHarnessError",
    "Phase1PocHardwareObservations",
    "Phase1PocProviderAttemptObservation",
    "Phase1PocRunJournalV1",
    "Phase1PocSafetyObservation",
    "Phase1PocSimulatedTurnObservation",
    "Phase1PocTurnObservation",
    "Phase1PocUntrustedEvidenceEnvelopeV1",
    "ProviderDisposition",
    "SafetyKind",
    "build_phase1_poc_evidence",
    "build_phase1_poc_untrusted_evidence_envelope",
    "canonical_phase1_poc_evidence",
    "canonical_phase1_poc_untrusted_evidence_envelope",
    "observations_from_phase1_poc_journal_report",
]
