"""Content-minimized evidence contract for the first physical Reachy POC."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Annotated, Literal, Protocol, TypeAlias

from pydantic import Field, model_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    parse_contract_json,
)

Sha256: TypeAlias = Annotated[  # noqa: UP040 -- Python 3.11 compatibility.
    str,
    Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"),
]
CommitSha: TypeAlias = Annotated[  # noqa: UP040 -- Python 3.11 compatibility.
    str,
    Field(min_length=40, max_length=40, pattern=r"^[0-9a-f]{40}$"),
]
Count: TypeAlias = Annotated[  # noqa: UP040 -- Python 3.11 compatibility.
    int, Field(ge=0, le=JCS_MAX_SAFE_INTEGER)
]
Generation: TypeAlias = Annotated[  # noqa: UP040 -- Python 3.11 compatibility.
    int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)
]
LatencyMs: TypeAlias = Annotated[  # noqa: UP040 -- Python 3.11 compatibility.
    int, Field(ge=0, le=120_000)
]
LanguageKey: TypeAlias = Literal[  # noqa: UP040 -- Python 3.11 compatibility.
    "english", "hindi", "hinglish"
]
SafetyKind: TypeAlias = Literal[  # noqa: UP040 -- Python 3.11 compatibility.
    "stop", "privacy"
]
OwnerDecision: TypeAlias = Literal[  # noqa: UP040 -- Python 3.11 compatibility.
    "keep", "rework", "stop"
]
ProviderDisposition: TypeAlias = Literal[  # noqa: UP040 -- Python 3.11 compatibility.
    "settled", "released", "unreconciled"
]
FaultKind: TypeAlias = Literal[  # noqa: UP040 -- Python 3.11 compatibility.
    "wan_loss",
    "dns_failure",
    "provider_timeout",
    "provider_429",
    "provider_5xx",
    "malformed_output",
    "reachy_reconnect",
    "core_restart",
    "stop_during_capture",
    "stop_during_stt",
    "stop_during_reasoning",
    "stop_during_tts",
    "stop_during_playback",
    "privacy_during_capture",
    "privacy_during_stt",
    "privacy_during_reasoning",
    "privacy_during_tts",
    "privacy_during_playback",
]

PHASE1_POC_FAULT_KINDS: tuple[FaultKind, ...] = (
    "wan_loss",
    "dns_failure",
    "provider_timeout",
    "provider_429",
    "provider_5xx",
    "malformed_output",
    "reachy_reconnect",
    "core_restart",
    "stop_during_capture",
    "stop_during_stt",
    "stop_during_reasoning",
    "stop_during_tts",
    "stop_during_playback",
    "privacy_during_capture",
    "privacy_during_stt",
    "privacy_during_reasoning",
    "privacy_during_tts",
    "privacy_during_playback",
)

_TURN_COUNT = 30
_SIMULATED_TURN_COUNT = 50
_SAFETY_TRIAL_COUNT = 20
_LANGUAGE_BUCKET_SIZE = 10
_MIN_COMPLETED_TURNS = 27
_MIN_LANGUAGE_MATCHES = 9
_WAKE_ACK_P95_LIMIT_MS = 500
_FIRST_AUDIO_P95_TARGET_MS = 4_000
_STOP_PRIVACY_P95_LIMIT_MS = 250
_HARD_CAP_MICRO_SGD = 150_000_000
_MAX_EVIDENCE_BYTES = 262_144
_MAX_PROVIDER_ATTEMPTS = 256


class Phase1PocEvidenceError(ValueError):
    """Content-free rejection of malformed, unbound, or unacceptable evidence."""

    def __init__(self) -> None:
        super().__init__("phase1-poc-evidence-rejected")

    def __repr__(self) -> str:
        return "Phase1PocEvidenceError()"


class Phase1PocProvenanceVerifier(Protocol):
    """Future trusted port for commissioned-device and provider receipts."""

    def verify_physical_evidence(self, *, canonical_evidence: bytes) -> None:
        """Verify trusted provenance or raise without returning caller assertions."""


class Phase1PocAcceptanceV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-acceptance.v1"]
    verifier_version: Literal["phase1-poc-acceptance-v1"]
    phase1_poc_evidence_sha256: Sha256
    source_commit: CommitSha
    a05_evidence_sha256: Sha256
    a05_bundle_sha256: Sha256
    capability_report_sha256: Sha256
    commissioning_state_sha256: Sha256
    runtime_inventory_sha256: Sha256
    wake_model_receipt_sha256: Sha256
    stop_model_receipt_sha256: Sha256
    vad_model_receipt_sha256: Sha256
    provider_evidence_sha256: Sha256
    active_generation: Generation
    owner_decision: Literal["keep"]
    owner_decision_receipt_sha256: Sha256


class Phase1PocOwnerDecisionV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-owner-decision.v1"]
    verifier_version: Literal["phase1-poc-acceptance-v1"]
    phase1_poc_evidence_sha256: Sha256
    active_generation: Generation
    owner_decision: Literal["keep"]


class Phase1PocTurnRecordV1(ContractModel):
    trial_index: Annotated[int, Field(ge=1, le=_TURN_COUNT)]
    language: LanguageKey
    completed: bool
    language_matched: bool
    wake_ack_ms: LatencyMs
    first_audio_ms: LatencyMs | None
    duplicate_request_count: Count
    duplicate_speech_count: Count
    late_playback_count: Count
    continued_after_cancellation_count: Count
    unbounded_task_count: Count
    unbounded_queue_count: Count


class Phase1PocSafetyRecordV1(ContractModel):
    trial_index: Annotated[int, Field(ge=1, le=_SAFETY_TRIAL_COUNT)]
    kind: SafetyKind
    latency_ms: Annotated[int, Field(ge=0, le=3_500)]
    new_outbound_media_blocked: bool
    capture_stopped: bool
    playback_stopped: bool
    motion_stopped: bool
    owned_buffers_cleared: bool
    acknowledged: bool

    @property
    def complete(self) -> bool:
        return all(
            (
                self.new_outbound_media_blocked,
                self.capture_stopped,
                self.playback_stopped,
                self.motion_stopped,
                self.owned_buffers_cleared,
                self.acknowledged,
            )
        )


class Phase1PocSimulatedTurnRecordV1(ContractModel):
    trial_index: Annotated[int, Field(ge=1, le=_SIMULATED_TURN_COUNT)]
    duplicate_request_count: Count
    duplicate_speech_count: Count
    late_playback_count: Count
    continued_after_cancellation_count: Count
    unbounded_task_count: Count
    unbounded_queue_count: Count


class Phase1PocFaultOutcomeV1(ContractModel):
    kind: FaultKind
    safe_local_error: bool
    no_unbounded_retry: bool
    no_duplicate_speech: bool
    no_stale_continuation: bool
    budget_reconciled: bool

    @property
    def complete(self) -> bool:
        return all(
            (
                self.safe_local_error,
                self.no_unbounded_retry,
                self.no_duplicate_speech,
                self.no_stale_continuation,
                self.budget_reconciled,
            )
        )


class Phase1PocProviderAttemptRecordV1(ContractModel):
    attempt_index: Annotated[int, Field(ge=1, le=_MAX_PROVIDER_ATTEMPTS)]
    reservation_sha256: Sha256
    disposition: ProviderDisposition
    provider_receipt_sha256: Sha256 | None
    reserved_cost_micro_sgd: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)]
    charged_cost_micro_sgd: Count
    retry_count: Count
    redirect_count: Count
    route_reviewed: bool

    @model_validator(mode="after")
    def receipt_and_disposition_are_consistent(self) -> Phase1PocProviderAttemptRecordV1:
        if (self.disposition == "settled") != (self.provider_receipt_sha256 is not None):
            raise ValueError("only settled attempts have provider receipts")
        if self.disposition == "released" and self.charged_cost_micro_sgd != 0:
            raise ValueError("released attempts cannot carry charged cost")
        return self


class Phase1PocProviderEvidenceV1(ContractModel):
    attempt_records: Annotated[
        tuple[Phase1PocProviderAttemptRecordV1, ...],
        Field(min_length=1, max_length=_MAX_PROVIDER_ATTEMPTS),
    ]
    real_provider_receipt_count: Count
    reserved_attempt_count: Count
    settled_attempt_count: Count
    released_attempt_count: Count
    unreconciled_attempt_count: Count
    retry_count: Count
    redirect_count: Count
    unreviewed_route_count: Count
    total_cost_micro_sgd: Count

    @model_validator(mode="after")
    def summaries_match_attempt_records(self) -> Phase1PocProviderEvidenceV1:
        expected_indexes = tuple(range(1, len(self.attempt_records) + 1))
        if tuple(record.attempt_index for record in self.attempt_records) != expected_indexes:
            raise ValueError("provider attempt records must use ordered unique indexes")
        reservations = tuple(record.reservation_sha256 for record in self.attempt_records)
        if len(set(reservations)) != len(reservations):
            raise ValueError("provider reservation bindings must be unique")
        receipts = tuple(
            record.provider_receipt_sha256
            for record in self.attempt_records
            if record.provider_receipt_sha256 is not None
        )
        if len(set(receipts)) != len(receipts):
            raise ValueError("provider receipt bindings must be unique")
        expected_summaries = (
            len(receipts),
            len(self.attempt_records),
            sum(record.disposition == "settled" for record in self.attempt_records),
            sum(record.disposition == "released" for record in self.attempt_records),
            sum(record.disposition == "unreconciled" for record in self.attempt_records),
            sum(record.retry_count for record in self.attempt_records),
            sum(record.redirect_count for record in self.attempt_records),
            sum(not record.route_reviewed for record in self.attempt_records),
            sum(record.charged_cost_micro_sgd for record in self.attempt_records),
        )
        observed_summaries = (
            self.real_provider_receipt_count,
            self.reserved_attempt_count,
            self.settled_attempt_count,
            self.released_attempt_count,
            self.unreconciled_attempt_count,
            self.retry_count,
            self.redirect_count,
            self.unreviewed_route_count,
            self.total_cost_micro_sgd,
        )
        if observed_summaries != expected_summaries:
            raise ValueError("provider summaries must match attempt records")
        return self


class Phase1PocRetentionEvidenceV1(ContractModel):
    prewake_cloud_byte_count: Count
    retained_raw_audio_count: Count
    retained_transcript_count: Count
    retained_prompt_count: Count
    retained_answer_count: Count
    retained_provider_body_count: Count
    sentinel_finding_count: Count


class Phase1PocResourceEvidenceV1(ContractModel):
    orphan_task_count: Count
    file_descriptor_growth_count: Count
    queue_growth_count: Count


class Phase1PocEvidenceV1(ContractModel):
    schema_version: Literal["tuntun.phase1-poc-evidence.v1"]
    source_commit: CommitSha
    a05_evidence_sha256: Sha256
    capability_report_sha256: Sha256
    commissioning_state_sha256: Sha256
    runtime_inventory_sha256: Sha256
    wake_model_receipt_sha256: Sha256
    stop_model_receipt_sha256: Sha256
    vad_model_receipt_sha256: Sha256
    turn_records: Annotated[
        tuple[Phase1PocTurnRecordV1, ...],
        Field(min_length=_TURN_COUNT, max_length=_TURN_COUNT),
    ]
    simulated_turn_records: Annotated[
        tuple[Phase1PocSimulatedTurnRecordV1, ...],
        Field(min_length=_SIMULATED_TURN_COUNT, max_length=_SIMULATED_TURN_COUNT),
    ]
    safety_records: Annotated[
        tuple[Phase1PocSafetyRecordV1, ...],
        Field(min_length=_SAFETY_TRIAL_COUNT, max_length=_SAFETY_TRIAL_COUNT),
    ]
    fault_outcomes: Annotated[
        tuple[Phase1PocFaultOutcomeV1, ...],
        Field(
            min_length=len(PHASE1_POC_FAULT_KINDS),
            max_length=len(PHASE1_POC_FAULT_KINDS),
        ),
    ]
    provider: Phase1PocProviderEvidenceV1
    retention: Phase1PocRetentionEvidenceV1
    resources: Phase1PocResourceEvidenceV1
    owner_decision: OwnerDecision

    @model_validator(mode="after")
    def records_are_canonical_complete_sets(self) -> Phase1PocEvidenceV1:
        if tuple(record.trial_index for record in self.turn_records) != tuple(
            range(1, _TURN_COUNT + 1)
        ):
            raise ValueError("turn records must be ordered 1..30")
        expected_languages = (
            ("english",) * _LANGUAGE_BUCKET_SIZE
            + ("hindi",) * _LANGUAGE_BUCKET_SIZE
            + ("hinglish",) * _LANGUAGE_BUCKET_SIZE
        )
        if tuple(record.language for record in self.turn_records) != expected_languages:
            raise ValueError("turn language buckets must be canonical")
        if tuple(record.trial_index for record in self.simulated_turn_records) != tuple(
            range(1, _SIMULATED_TURN_COUNT + 1)
        ):
            raise ValueError("simulated turn records must be ordered 1..50")
        if tuple(record.trial_index for record in self.safety_records) != tuple(
            range(1, _SAFETY_TRIAL_COUNT + 1)
        ):
            raise ValueError("safety records must be ordered 1..20")
        expected_safety_kinds = ("stop",) * 10 + ("privacy",) * 10
        if tuple(record.kind for record in self.safety_records) != expected_safety_kinds:
            raise ValueError("safety kind buckets must be canonical")
        if tuple(outcome.kind for outcome in self.fault_outcomes) != PHASE1_POC_FAULT_KINDS:
            raise ValueError("fault outcomes must be canonical and complete")
        return self


@dataclass(frozen=True, slots=True)
class Phase1PocVerificationResult:
    complete: bool
    gate_qualified: bool
    provenance_verified: bool
    accepted: bool
    completed_turn_count: int
    language_match_counts: Mapping[str, int]
    wake_ack_p95_ms: int
    first_audio_p95_ms: int | None
    stop_privacy_p95_ms: int
    failures: tuple[str, ...]


def verify_phase1_poc_evidence(
    raw: bytes,
    *,
    expected_source_commit: str,
    expected_a05_evidence_sha256: str,
    expected_capability_report_sha256: str,
    expected_commissioning_state_sha256: str,
    expected_runtime_inventory_sha256: str,
    expected_wake_model_receipt_sha256: str,
    expected_stop_model_receipt_sha256: str,
    expected_vad_model_receipt_sha256: str,
    expected_active_generation: int | None = None,
    require_accepted: bool = False,
    provenance_verifier: Phase1PocProvenanceVerifier | None = None,
) -> Phase1PocVerificationResult:
    if type(require_accepted) is not bool:
        raise Phase1PocEvidenceError
    # The trusted commissioned-device/provider receipt implementation is not yet
    # present. Refuse arbitrary injected runners until that concrete adapter and
    # its pinned trust roots are part of the hardware-collection slice.
    if provenance_verifier is not None:
        raise Phase1PocEvidenceError
    try:
        evidence = parse_contract_json(
            Phase1PocEvidenceV1,
            raw,
            max_bytes=_MAX_EVIDENCE_BYTES,
            require_canonical=True,
        )
    except (ContractParseError, RecursionError, ValueError):
        raise Phase1PocEvidenceError from None

    expected_bindings = (
        (evidence.source_commit, expected_source_commit, _is_commit_sha),
        (evidence.a05_evidence_sha256, expected_a05_evidence_sha256, _is_sha256),
        (
            evidence.capability_report_sha256,
            expected_capability_report_sha256,
            _is_sha256,
        ),
        (
            evidence.commissioning_state_sha256,
            expected_commissioning_state_sha256,
            _is_sha256,
        ),
        (
            evidence.runtime_inventory_sha256,
            expected_runtime_inventory_sha256,
            _is_sha256,
        ),
        (
            evidence.wake_model_receipt_sha256,
            expected_wake_model_receipt_sha256,
            _is_sha256,
        ),
        (
            evidence.stop_model_receipt_sha256,
            expected_stop_model_receipt_sha256,
            _is_sha256,
        ),
        (
            evidence.vad_model_receipt_sha256,
            expected_vad_model_receipt_sha256,
            _is_sha256,
        ),
    )
    if expected_active_generation is not None and (
        type(expected_active_generation) is not int
        or not 1 <= expected_active_generation <= JCS_MAX_SAFE_INTEGER
    ):
        raise Phase1PocEvidenceError
    if any(
        not validator(expected) or observed != expected
        for observed, expected, validator in expected_bindings
    ):
        raise Phase1PocEvidenceError

    completed_turn_count = sum(record.completed for record in evidence.turn_records)
    language_match_counts = {
        language: sum(
            record.completed and record.language_matched
            for record in evidence.turn_records
            if record.language == language
        )
        for language in ("english", "hindi", "hinglish")
    }
    wake_ack_p95_ms = _nearest_rank_p95(
        tuple(record.wake_ack_ms for record in evidence.turn_records)
    )
    first_audio_values = tuple(
        record.first_audio_ms
        for record in evidence.turn_records
        if record.completed and record.first_audio_ms is not None
    )
    first_audio_p95_ms = (
        _nearest_rank_p95(first_audio_values)
        if len(first_audio_values) >= _MIN_COMPLETED_TURNS
        else None
    )
    stop_privacy_p95_ms = max(
        _nearest_rank_p95(
            tuple(record.latency_ms for record in evidence.safety_records if record.kind == kind)
        )
        for kind in ("stop", "privacy")
    )

    failures: list[str] = []
    if completed_turn_count < _MIN_COMPLETED_TURNS:
        failures.append("turn_completion")
    for language in ("english", "hindi", "hinglish"):
        if language_match_counts[language] < _MIN_LANGUAGE_MATCHES:
            failures.append(f"language_match:{language}")
    if wake_ack_p95_ms > _WAKE_ACK_P95_LIMIT_MS:
        failures.append("wake_ack_p95")
    if (
        any(record.completed and record.first_audio_ms is None for record in evidence.turn_records)
        or first_audio_p95_ms is None
        or first_audio_p95_ms > _FIRST_AUDIO_P95_TARGET_MS
    ):
        failures.append("first_audio_p95")
    if stop_privacy_p95_ms > _STOP_PRIVACY_P95_LIMIT_MS:
        failures.append("stop_privacy_p95")
    if any(not record.complete for record in evidence.safety_records):
        failures.append("stop_privacy_effect")
    if any(
        any(
            (
                record.duplicate_request_count,
                record.duplicate_speech_count,
                record.late_playback_count,
                record.continued_after_cancellation_count,
            )
        )
        for record in evidence.turn_records
    ) or any(
        any(
            (
                record.duplicate_request_count,
                record.duplicate_speech_count,
                record.late_playback_count,
                record.continued_after_cancellation_count,
            )
        )
        for record in evidence.simulated_turn_records
    ):
        failures.append("duplicate_or_late_effect")
    if any(not outcome.complete for outcome in evidence.fault_outcomes):
        failures.append("fault_matrix")
    provider = evidence.provider
    if provider.unreconciled_attempt_count != 0 or any(
        record.charged_cost_micro_sgd > record.reserved_cost_micro_sgd
        for record in provider.attempt_records
    ):
        failures.append("provider_reconciliation")
    if (
        provider.real_provider_receipt_count < completed_turn_count
        or provider.retry_count != 0
        or provider.redirect_count != 0
        or provider.unreviewed_route_count != 0
    ):
        failures.append("provider_boundary")
    if provider.total_cost_micro_sgd >= _HARD_CAP_MICRO_SGD:
        failures.append("provider_hard_cap")
    if any(evidence.retention.model_dump(mode="python").values()):
        failures.append("retention")
    if (
        any(evidence.resources.model_dump(mode="python").values())
        or any(
            record.unbounded_task_count or record.unbounded_queue_count
            for record in evidence.turn_records
        )
        or any(
            record.unbounded_task_count or record.unbounded_queue_count
            for record in evidence.simulated_turn_records
        )
    ):
        failures.append("resource_growth")
    if evidence.owner_decision != "keep":
        failures.append("owner_decision")

    if (
        first_audio_p95_ms is not None
        and first_audio_p95_ms > _FIRST_AUDIO_P95_TARGET_MS
        and evidence.owner_decision == "keep"
    ):
        raise Phase1PocEvidenceError

    result = Phase1PocVerificationResult(
        complete=True,
        gate_qualified=not failures,
        provenance_verified=False,
        accepted=False,
        completed_turn_count=completed_turn_count,
        language_match_counts=MappingProxyType(language_match_counts),
        wake_ack_p95_ms=wake_ack_p95_ms,
        first_audio_p95_ms=first_audio_p95_ms,
        stop_privacy_p95_ms=stop_privacy_p95_ms,
        failures=tuple(failures),
    )
    if require_accepted:
        raise Phase1PocEvidenceError
    return result


def render_phase1_poc_evidence_schema() -> bytes:
    return (
        json.dumps(Phase1PocEvidenceV1.model_json_schema(), indent=2, sort_keys=True).encode(
            "utf-8"
        )
        + b"\n"
    )


def render_phase1_poc_acceptance_schema() -> bytes:
    return (
        json.dumps(Phase1PocAcceptanceV1.model_json_schema(), indent=2, sort_keys=True).encode(
            "utf-8"
        )
        + b"\n"
    )


def render_phase1_poc_owner_decision_schema() -> bytes:
    return (
        json.dumps(Phase1PocOwnerDecisionV1.model_json_schema(), indent=2, sort_keys=True).encode(
            "utf-8"
        )
        + b"\n"
    )


def _nearest_rank_p95(values: tuple[int, ...]) -> int:
    if not values:
        raise Phase1PocEvidenceError
    ordered = sorted(values)
    rank = (95 * len(ordered) + 99) // 100
    return ordered[rank - 1]


def _is_sha256(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_commit_sha(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 40
        and all(character in "0123456789abcdef" for character in value)
    )


__all__ = [
    "PHASE1_POC_FAULT_KINDS",
    "Phase1PocAcceptanceV1",
    "Phase1PocEvidenceError",
    "Phase1PocEvidenceV1",
    "Phase1PocFaultOutcomeV1",
    "Phase1PocOwnerDecisionV1",
    "Phase1PocProviderEvidenceV1",
    "Phase1PocProvenanceVerifier",
    "Phase1PocProviderAttemptRecordV1",
    "Phase1PocResourceEvidenceV1",
    "Phase1PocRetentionEvidenceV1",
    "Phase1PocSafetyRecordV1",
    "Phase1PocSimulatedTurnRecordV1",
    "Phase1PocTurnRecordV1",
    "Phase1PocVerificationResult",
    "render_phase1_poc_acceptance_schema",
    "render_phase1_poc_evidence_schema",
    "render_phase1_poc_owner_decision_schema",
    "verify_phase1_poc_evidence",
]
