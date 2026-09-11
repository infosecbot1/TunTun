from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.poc.phase1_hardware_harness import (
    require_phase1_poc_hardware_gate,
    write_owner_only_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocEvidenceV1,
    verify_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_hardware_harness import (
    LanguageKey,
    Phase1PocAudioShapeObservation,
    Phase1PocEvidenceBindings,
    Phase1PocHardwareHarnessError,
    Phase1PocHardwareObservations,
    Phase1PocProviderAttemptObservation,
    Phase1PocSafetyObservation,
    Phase1PocSimulatedTurnObservation,
    Phase1PocTurnObservation,
    build_phase1_poc_evidence,
    canonical_phase1_poc_evidence,
)

SOURCE_COMMIT = "a" * 40
A05_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64


def _bindings() -> Phase1PocEvidenceBindings:
    return Phase1PocEvidenceBindings(
        source_commit=SOURCE_COMMIT,
        a05_evidence_sha256=A05_SHA256,
        capability_report_sha256=CAPABILITY_SHA256,
        commissioning_state_sha256=COMMISSIONING_SHA256,
        runtime_inventory_sha256=RUNTIME_SHA256,
        wake_model_receipt_sha256=WAKE_MODEL_SHA256,
        stop_model_receipt_sha256=STOP_MODEL_SHA256,
        vad_model_receipt_sha256=VAD_MODEL_SHA256,
    )


def _observations(
    *,
    audio_shape: Phase1PocAudioShapeObservation | None = None,
    turn_count: int = 30,
) -> Phase1PocHardwareObservations:
    languages: tuple[LanguageKey, ...] = ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
    return Phase1PocHardwareObservations(
        audio_shape=audio_shape
        or Phase1PocAudioShapeObservation(
            sample_rate_hz=16_000,
            channel_count=1,
            sample_width_bytes=2,
            observed_frame_count=16_000,
            dropped_frame_count=0,
            discontinuity_count=0,
            non_monotonic_timestamp_count=0,
        ),
        turn_records=tuple(
            Phase1PocTurnObservation(
                trial_index=index,
                language=language,
                completed=True,
                language_matched=True,
                wake_ack_ms=200,
                first_audio_ms=2_500,
                duplicate_request_count=0,
                duplicate_speech_count=0,
                late_playback_count=0,
                continued_after_cancellation_count=0,
                unbounded_task_count=0,
                unbounded_queue_count=0,
            )
            for index, language in tuple(enumerate(languages, start=1))[:turn_count]
        ),
        simulated_turn_records=tuple(
            Phase1PocSimulatedTurnObservation(
                trial_index=index,
                duplicate_request_count=0,
                duplicate_speech_count=0,
                late_playback_count=0,
                continued_after_cancellation_count=0,
                unbounded_task_count=0,
                unbounded_queue_count=0,
            )
            for index in range(1, 51)
        ),
        safety_records=tuple(
            Phase1PocSafetyObservation(
                trial_index=index,
                kind="stop" if index <= 10 else "privacy",
                latency_ms=125,
                new_outbound_media_blocked=True,
                capture_stopped=True,
                playback_stopped=True,
                motion_stopped=True,
                owned_buffers_cleared=True,
                acknowledged=True,
            )
            for index in range(1, 21)
        ),
        provider_attempts=tuple(
            Phase1PocProviderAttemptObservation(
                attempt_index=index,
                reservation_sha256=f"{1_000 + index:064x}",
                disposition="settled",
                provider_receipt_sha256=f"{2_000 + index:064x}",
                reserved_cost_micro_sgd=1_000_000,
                charged_cost_micro_sgd=500_000,
                retry_count=0,
                redirect_count=0,
                route_reviewed=True,
            )
            for index in range(1, 31)
        ),
        retention_counts={
            "prewake_cloud_byte_count": 0,
            "retained_raw_audio_count": 0,
            "retained_transcript_count": 0,
            "retained_prompt_count": 0,
            "retained_answer_count": 0,
            "retained_provider_body_count": 0,
            "sentinel_finding_count": 0,
        },
        resource_counts={
            "orphan_task_count": 0,
            "file_descriptor_growth_count": 0,
            "queue_growth_count": 0,
        },
        fault_outcomes={
            kind: {
                "safe_local_error": True,
                "no_unbounded_retry": True,
                "no_duplicate_speech": True,
                "no_stale_continuation": True,
                "budget_reconciled": True,
            }
            for kind in PHASE1_POC_FAULT_KINDS
        },
        owner_decision="keep",
    )


def test_gate_requires_exact_hardware_and_task14_opt_in_before_collector_use() -> None:
    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-hardware-gate-denied"):
        require_phase1_poc_hardware_gate(
            {
                "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
                "TUNTUN_PHASE1_POC_HARDWARE": "yes",
                "TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES": "1",
            }
        )


def test_content_free_observations_emit_phase1_contract_without_private_text() -> None:
    raw = canonical_phase1_poc_evidence(_bindings(), _observations())
    evidence = Phase1PocEvidenceV1.model_validate_json(raw)

    assert evidence.turn_records[0].language == "english"
    assert evidence.turn_records[0].wake_ack_ms == 200
    assert "secret family utterance" not in raw.decode("utf-8")
    result = verify_phase1_poc_evidence(
        raw,
        expected_source_commit=SOURCE_COMMIT,
        expected_a05_evidence_sha256=A05_SHA256,
        expected_capability_report_sha256=CAPABILITY_SHA256,
        expected_commissioning_state_sha256=COMMISSIONING_SHA256,
        expected_runtime_inventory_sha256=RUNTIME_SHA256,
        expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
        expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
        expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
    )
    assert result.gate_qualified is True
    assert result.accepted is False


@pytest.mark.parametrize(
    "audio_shape",
    (
        Phase1PocAudioShapeObservation(
            sample_rate_hz=48_000,
            channel_count=1,
            sample_width_bytes=2,
            observed_frame_count=48_000,
            dropped_frame_count=0,
            discontinuity_count=0,
            non_monotonic_timestamp_count=0,
        ),
        Phase1PocAudioShapeObservation(
            sample_rate_hz=16_000,
            channel_count=1,
            sample_width_bytes=2,
            observed_frame_count=16_000,
            dropped_frame_count=1,
            discontinuity_count=0,
            non_monotonic_timestamp_count=0,
        ),
    ),
)
def test_audio_shape_and_continuity_must_pass_before_evidence_emission(
    audio_shape: Phase1PocAudioShapeObservation,
) -> None:
    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-audio-shape-rejected"):
        build_phase1_poc_evidence(_bindings(), _observations(audio_shape=audio_shape))


def test_partial_physical_turn_collection_cannot_emit_phase1_evidence() -> None:
    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-observations-rejected"):
        build_phase1_poc_evidence(_bindings(), _observations(turn_count=29))


def test_owner_only_writer_refuses_to_overwrite_or_create_group_readable_evidence(
    tmp_path: Path,
) -> None:
    output = tmp_path / "phase1-poc-hardware-evidence.json"
    raw = canonical_bytes(build_phase1_poc_evidence(_bindings(), _observations()))

    write_owner_only_phase1_poc_evidence(output, raw)

    assert json.loads(output.read_text(encoding="utf-8"))["schema_version"] == (
        "tuntun.phase1-poc-evidence.v1"
    )
    assert output.stat().st_mode & 0o777 == 0o600
    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-output-exists"):
        write_owner_only_phase1_poc_evidence(output, raw)


def test_writer_rejects_oversized_evidence_before_opening_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened = False

    def fail_open(*_args: object, **_kwargs: object) -> int:
        nonlocal opened
        opened = True
        raise AssertionError("output should not be opened for oversized evidence")

    monkeypatch.setattr(os, "open", fail_open)

    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-output-rejected"):
        write_owner_only_phase1_poc_evidence(tmp_path / "phase1-poc.json", b"x" * 262_145)

    assert opened is False


def test_writer_rejects_zero_byte_os_write_without_spinning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    def zero_then_forbidden(fd: int, raw: bytes) -> int:
        nonlocal calls
        del fd, raw
        calls += 1
        if calls == 1:
            return 0
        raise AssertionError("zero-byte write retried instead of failing closed")

    monkeypatch.setattr(os, "write", zero_then_forbidden)

    with pytest.raises(Phase1PocHardwareHarnessError, match="phase1-poc-output-rejected"):
        write_owner_only_phase1_poc_evidence(tmp_path / "phase1-poc.json", b"{}")

    assert calls == 1
