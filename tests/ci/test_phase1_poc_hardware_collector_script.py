from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocEvidenceError,
    verify_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_hardware_harness import (
    LanguageKey,
    Phase1PocAudioShapeObservation,
    Phase1PocHardwareObservations,
    Phase1PocProviderAttemptObservation,
    Phase1PocSafetyObservation,
    Phase1PocSimulatedTurnObservation,
    Phase1PocTurnObservation,
)

import scripts.collect_phase1_poc_hardware_evidence as collector_script

SOURCE_COMMIT = "a" * 40
A05_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64
PRIVATE_SENTINEL = "private sentinel: guest said open the family vault"


class _Collector:
    def collect(self) -> Phase1PocHardwareObservations:
        languages: tuple[LanguageKey, ...] = (
            ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
        )
        return Phase1PocHardwareObservations(
            audio_shape=Phase1PocAudioShapeObservation(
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
                for index, language in enumerate(languages, start=1)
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


class _PrivateRuntimeErrorCollector:
    def collect(self) -> Phase1PocHardwareObservations:
        raise RuntimeError(PRIVATE_SENTINEL)


class _PrivateBaseException(BaseException):
    pass


class _PrivateBaseExceptionCollector:
    def collect(self) -> Phase1PocHardwareObservations:
        raise _PrivateBaseException(PRIVATE_SENTINEL)


def _arguments(output: Path) -> list[str]:
    return [
        "--output",
        str(output),
        "--expected-source-commit",
        SOURCE_COMMIT,
        "--expected-a05-evidence-sha256",
        A05_SHA256,
        "--expected-capability-report-sha256",
        CAPABILITY_SHA256,
        "--expected-commissioning-state-sha256",
        COMMISSIONING_SHA256,
        "--expected-runtime-inventory-sha256",
        RUNTIME_SHA256,
        "--expected-wake-model-receipt-sha256",
        WAKE_MODEL_SHA256,
        "--expected-stop-model-receipt-sha256",
        STOP_MODEL_SHA256,
        "--expected-vad-model-receipt-sha256",
        VAD_MODEL_SHA256,
    ]


def _gate_env() -> dict[str, str]:
    return {
        "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
        "TUNTUN_PHASE1_POC_HARDWARE": "1",
        "TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES": "1",
    }


def test_script_rejects_before_collector_construction_without_exact_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    constructed = False

    def factory() -> _Collector:
        nonlocal constructed
        constructed = True
        return _Collector()

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
            collector_factory=factory,
        )

    assert raised.value.code == 70
    assert constructed is False
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-hardware-gate-denied\n"


def test_script_fails_closed_when_no_trusted_collector_is_wired(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    with pytest.raises(SystemExit) as raised:
        collector_script.main(_arguments(output), environ=_gate_env())

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-hardware-collector-unavailable\n"


def test_script_writes_owner_only_evidence_from_injected_collector(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    assert (
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )
        == 0
    )

    assert output.exists()
    assert output.stat().st_mode & 0o777 == 0o600
    assert b"secret family utterance" not in output.read_bytes()
    with pytest.raises(Phase1PocEvidenceError, match="phase1-poc-evidence-rejected"):
        verify_phase1_poc_evidence(
            output.read_bytes(),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
            require_accepted=True,
        )
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


@pytest.mark.parametrize(
    "collector_factory",
    (_PrivateRuntimeErrorCollector, _PrivateBaseExceptionCollector),
)
def test_script_normalizes_collector_failures_without_private_text(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    collector_factory: collector_script.CollectorFactory,
) -> None:
    output = tmp_path / "phase1-poc.json"

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=collector_factory,
        )

    captured = capsys.readouterr()
    assert raised.value.code == 70
    assert output.exists() is False
    assert captured.err == "phase1-poc-hardware-evidence-rejected\n"
    assert PRIVATE_SENTINEL not in captured.err
    assert PRIVATE_SENTINEL not in captured.out


@pytest.mark.parametrize(
    "exception",
    (
        asyncio.CancelledError(PRIVATE_SENTINEL),
        KeyboardInterrupt(PRIVATE_SENTINEL),
        SystemExit(31),
        GeneratorExit(PRIVATE_SENTINEL),
    ),
)
def test_script_reraises_collector_control_flow_exceptions(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    exception: BaseException,
) -> None:
    output = tmp_path / "phase1-poc.json"

    class Collector:
        def collect(self) -> Phase1PocHardwareObservations:
            raise exception

    with pytest.raises(type(exception)) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=Collector,
        )

    captured = capsys.readouterr()
    assert output.exists() is False
    assert captured.out == ""
    assert captured.err == ""
    if isinstance(exception, SystemExit):
        assert isinstance(raised.value, SystemExit)
        assert raised.value.code == 31


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO support required")
def test_script_refuses_existing_output_node(tmp_path: Path) -> None:
    output = tmp_path / "phase1-poc.fifo"
    os.mkfifo(output, mode=0o600)

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )

    assert raised.value.code == 70
