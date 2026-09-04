"""Sanitized Reachy A0.5 evidence model and verifier."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_contracts.poc.framing import PttInputMode

Sha256 = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
CommitSha = Annotated[str, Field(min_length=40, max_length=40, pattern=r"^[0-9a-f]{40}$")]
EvidenceStatus = Literal["not_run", "failed", "passed"]
LanguageKey = Literal["english", "hindi", "hinglish"]
LimitationCode = Literal[
    "aec_unavailable",
    "doa_unavailable",
    "local_input_unavailable",
    "rtc_unqualified",
    "physical_gate_not_run",
    "live_cloud_gate_not_run",
    "removal_pending",
    "decommission_pending",
]


class ReachyA05EvidenceError(ValueError):
    """Content-free evidence rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-evidence-rejected")

    def __repr__(self) -> str:
        return "ReachyA05EvidenceError()"


class ReachyA05StopRecordV1(ContractModel):
    trial_index: Annotated[int, Field(ge=1, le=20)]
    latency_ms: Annotated[int, Field(ge=0, le=3_500)]
    new_capture_rejected: bool
    recording_stopped: bool
    playback_stopped: bool
    motion_stopped: bool
    audio_reactive_disabled: bool
    owned_buffers_cleared: bool
    receipt_sent: bool
    acknowledged: bool

    @property
    def complete(self) -> bool:
        return all(
            (
                self.new_capture_rejected,
                self.recording_stopped,
                self.playback_stopped,
                self.motion_stopped,
                self.audio_reactive_disabled,
                self.owned_buffers_cleared,
                self.receipt_sent,
                self.acknowledged,
            )
        )


class ReachyA05StopStatisticsV1(ContractModel):
    min_ms: Annotated[int, Field(ge=0, le=3_500)]
    median_ms: Annotated[int, Field(ge=0, le=3_500)]
    p95_ms: Annotated[int, Field(ge=0, le=3_500)]
    max_ms: Annotated[int, Field(ge=0, le=3_500)]

    @classmethod
    def from_records(
        cls,
        records: tuple[ReachyA05StopRecordV1, ...],
    ) -> ReachyA05StopStatisticsV1:
        if type(records) is not tuple or len(records) != 20:
            raise ReachyA05EvidenceError
        latencies = sorted(record.latency_ms for record in records)
        median = (latencies[9] + latencies[10]) // 2
        p95 = latencies[18]
        return cls(min_ms=latencies[0], median_ms=median, p95_ms=p95, max_ms=latencies[-1])


class ReachyA05LanguageOutcomesV1(ContractModel):
    english: EvidenceStatus
    hindi: EvidenceStatus
    hinglish: EvidenceStatus


class ReachyA05EvidenceV1(ContractModel):
    schema_version: Literal["tuntun.reachy-a05-result.v1"]
    source_commit: CommitSha
    capability_report_sha256: Sha256
    commissioning_state_sha256: Sha256
    bundle_sha256: Sha256
    runtime_inventory_sha256: Sha256
    active_state_generation: Annotated[int, Field(ge=1, le=JCS_MAX_SAFE_INTEGER)] | None
    input_mode: PttInputMode
    media_eof: EvidenceStatus
    core_abort: EvidenceStatus
    terminal_cancel: EvidenceStatus
    local_cancel: EvidenceStatus
    stop_records: Annotated[tuple[ReachyA05StopRecordV1, ...], Field(min_length=0, max_length=20)]
    stop_statistics: ReachyA05StopStatisticsV1 | None
    language_outcomes: ReachyA05LanguageOutcomesV1
    live_cloud: EvidenceStatus
    removal: EvidenceStatus
    decommission: EvidenceStatus
    daemon_health: EvidenceStatus
    limitations: Annotated[tuple[LimitationCode, ...], Field(max_length=8)]

    @field_validator("stop_records", "limitations", mode="before")
    @classmethod
    def tuple_sequence_fields(cls, value: object) -> object:
        if type(value) is list:
            return tuple(value)
        return value

    @model_validator(mode="after")
    def stop_statistics_match_records(self) -> ReachyA05EvidenceV1:
        if len(self.stop_records) == 0:
            if self.stop_statistics is not None:
                raise ValueError("stop statistics require records")
            return self
        if len(self.stop_records) != 20:
            raise ValueError("stop records must be empty or exactly 20")
        expected_indexes = tuple(range(1, 21))
        if tuple(record.trial_index for record in self.stop_records) != expected_indexes:
            raise ValueError("stop records must be ordered 1..20")
        expected = ReachyA05StopStatisticsV1.from_records(self.stop_records)
        if self.stop_statistics != expected:
            raise ValueError("stop statistics mismatch")
        return self


@dataclass(frozen=True, slots=True)
class ReachyA05VerificationResult:
    source_matches: bool
    physical_ready: bool
    complete: bool
    missing_gates: tuple[str, ...]
    stop_statistics: ReachyA05StopStatisticsV1 | None


def verify_reachy_a05_evidence(
    raw: bytes,
    *,
    expected_source_commit: str,
    expected_bundle_sha256: str,
    expected_capability_report_sha256: str,
    expected_commissioning_state_sha256: str,
    expected_runtime_inventory_sha256: str,
    expected_active_state_generation: int | None = None,
    require_physical: bool = False,
    require_complete: bool = False,
) -> ReachyA05VerificationResult:
    try:
        evidence = parse_contract_json(
            ReachyA05EvidenceV1,
            raw,
            max_bytes=65_536,
            require_canonical=True,
        )
    except (ContractParseError, RecursionError, ValueError):
        raise ReachyA05EvidenceError from None
    if (
        not _is_sha256(expected_bundle_sha256)
        or not _is_sha256(expected_capability_report_sha256)
        or not _is_sha256(expected_commissioning_state_sha256)
        or not _is_sha256(expected_runtime_inventory_sha256)
        or not _is_commit_sha(expected_source_commit)
        or (
            expected_active_state_generation is not None
            and (
                type(expected_active_state_generation) is not int
                or not 1 <= expected_active_state_generation <= JCS_MAX_SAFE_INTEGER
            )
        )
    ):
        raise ReachyA05EvidenceError
    if (
        evidence.source_commit != expected_source_commit
        or evidence.bundle_sha256 != expected_bundle_sha256
        or evidence.capability_report_sha256 != expected_capability_report_sha256
        or evidence.commissioning_state_sha256 != expected_commissioning_state_sha256
        or evidence.runtime_inventory_sha256 != expected_runtime_inventory_sha256
    ):
        raise ReachyA05EvidenceError
    if (
        evidence.active_state_generation is not None
        and evidence.active_state_generation != expected_active_state_generation
    ):
        raise ReachyA05EvidenceError
    if _has_contradictory_limitations(evidence):
        raise ReachyA05EvidenceError
    missing = _missing_gates(evidence)
    physical_ready = not any(
        gate
        in {
            "media_eof",
            "core_abort",
            "terminal_cancel",
            "local_cancel",
            "twenty_stop_records",
        }
        for gate in missing
    )
    complete = physical_ready and not missing and not evidence.limitations
    if require_physical and not physical_ready:
        raise ReachyA05EvidenceError
    if require_complete and expected_active_state_generation is None:
        raise ReachyA05EvidenceError
    if require_complete and not complete:
        raise ReachyA05EvidenceError
    return ReachyA05VerificationResult(
        source_matches=True,
        physical_ready=physical_ready,
        complete=complete,
        missing_gates=missing,
        stop_statistics=evidence.stop_statistics,
    )


def render_result_schema() -> bytes:
    schema = ReachyA05EvidenceV1.model_json_schema()
    return json.dumps(schema, indent=2, sort_keys=True).encode("utf-8") + b"\n"


def canonical_evidence_bytes(evidence: ReachyA05EvidenceV1) -> bytes:
    return canonical_bytes(evidence)


def _missing_gates(evidence: ReachyA05EvidenceV1) -> tuple[str, ...]:
    missing: list[str] = []
    if evidence.active_state_generation is None:
        missing.append("active_state_generation")
    if evidence.media_eof != "passed":
        missing.append("media_eof")
    if evidence.core_abort != "passed":
        missing.append("core_abort")
    if evidence.terminal_cancel != "passed":
        missing.append("terminal_cancel")
    if evidence.local_cancel != "passed":
        missing.append("local_cancel")
    if len(evidence.stop_records) != 20 or any(
        not record.complete for record in evidence.stop_records
    ):
        missing.append("twenty_stop_records")
    if evidence.language_outcomes.english != "passed":
        missing.append("language_english")
    if evidence.language_outcomes.hindi != "passed":
        missing.append("language_hindi")
    if evidence.language_outcomes.hinglish != "passed":
        missing.append("language_hinglish")
    if evidence.live_cloud != "passed":
        missing.append("live_cloud")
    if evidence.removal != "passed":
        missing.append("removal")
    if evidence.decommission != "passed":
        missing.append("decommission")
    if evidence.daemon_health != "passed":
        missing.append("daemon_health")
    return tuple(missing)


def _has_contradictory_limitations(evidence: ReachyA05EvidenceV1) -> bool:
    limitations = set(evidence.limitations)
    if "physical_gate_not_run" in limitations and not _has_not_run_physical_gate(evidence):
        return True
    if "live_cloud_gate_not_run" in limitations and evidence.live_cloud != "not_run":
        return True
    if "removal_pending" in limitations and evidence.removal != "not_run":
        return True
    return "decommission_pending" in limitations and evidence.decommission != "not_run"


def _has_not_run_physical_gate(evidence: ReachyA05EvidenceV1) -> bool:
    return (
        evidence.media_eof == "not_run"
        or evidence.core_abort == "not_run"
        or evidence.terminal_cancel == "not_run"
        or evidence.local_cancel == "not_run"
        or len(evidence.stop_records) == 0
    )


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
    "ReachyA05EvidenceError",
    "ReachyA05EvidenceV1",
    "ReachyA05LanguageOutcomesV1",
    "ReachyA05StopRecordV1",
    "ReachyA05StopStatisticsV1",
    "ReachyA05VerificationResult",
    "canonical_evidence_bytes",
    "render_result_schema",
    "verify_reachy_a05_evidence",
]
