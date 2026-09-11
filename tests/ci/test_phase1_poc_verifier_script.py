from __future__ import annotations

import os
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocEvidenceV1,
)

from scripts.verify_phase1_poc_evidence import main

SOURCE_COMMIT = "a" * 40
A05_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64


def _evidence_bytes() -> bytes:
    languages = ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
    evidence = Phase1PocEvidenceV1.model_validate(
        {
            "schema_version": "tuntun.phase1-poc-evidence.v1",
            "source_commit": SOURCE_COMMIT,
            "a05_evidence_sha256": A05_SHA256,
            "capability_report_sha256": CAPABILITY_SHA256,
            "commissioning_state_sha256": COMMISSIONING_SHA256,
            "runtime_inventory_sha256": RUNTIME_SHA256,
            "wake_model_receipt_sha256": WAKE_MODEL_SHA256,
            "stop_model_receipt_sha256": STOP_MODEL_SHA256,
            "vad_model_receipt_sha256": VAD_MODEL_SHA256,
            "turn_records": tuple(
                {
                    "trial_index": index,
                    "language": language,
                    "completed": True,
                    "language_matched": True,
                    "wake_ack_ms": 200,
                    "first_audio_ms": 2_500,
                    "duplicate_request_count": 0,
                    "duplicate_speech_count": 0,
                    "late_playback_count": 0,
                    "continued_after_cancellation_count": 0,
                    "unbounded_task_count": 0,
                    "unbounded_queue_count": 0,
                }
                for index, language in enumerate(languages, start=1)
            ),
            "simulated_turn_records": tuple(
                {
                    "trial_index": index,
                    "duplicate_request_count": 0,
                    "duplicate_speech_count": 0,
                    "late_playback_count": 0,
                    "continued_after_cancellation_count": 0,
                    "unbounded_task_count": 0,
                    "unbounded_queue_count": 0,
                }
                for index in range(1, 51)
            ),
            "safety_records": tuple(
                {
                    "trial_index": index,
                    "kind": "stop" if index <= 10 else "privacy",
                    "latency_ms": 125,
                    "new_outbound_media_blocked": True,
                    "capture_stopped": True,
                    "playback_stopped": True,
                    "motion_stopped": True,
                    "owned_buffers_cleared": True,
                    "acknowledged": True,
                }
                for index in range(1, 21)
            ),
            "fault_outcomes": tuple(
                {
                    "kind": kind,
                    "safe_local_error": True,
                    "no_unbounded_retry": True,
                    "no_duplicate_speech": True,
                    "no_stale_continuation": True,
                    "budget_reconciled": True,
                }
                for kind in PHASE1_POC_FAULT_KINDS
            ),
            "provider": {
                "attempt_records": tuple(
                    {
                        "attempt_index": index,
                        "reservation_sha256": f"{1_000 + index:064x}",
                        "disposition": "settled",
                        "provider_receipt_sha256": f"{2_000 + index:064x}",
                        "reserved_cost_micro_sgd": 1_000_000,
                        "charged_cost_micro_sgd": 500_000,
                        "retry_count": 0,
                        "redirect_count": 0,
                        "route_reviewed": True,
                    }
                    for index in range(1, 31)
                ),
                "real_provider_receipt_count": 30,
                "reserved_attempt_count": 30,
                "settled_attempt_count": 30,
                "released_attempt_count": 0,
                "unreconciled_attempt_count": 0,
                "retry_count": 0,
                "redirect_count": 0,
                "unreviewed_route_count": 0,
                "total_cost_micro_sgd": 15_000_000,
            },
            "retention": {
                "prewake_cloud_byte_count": 0,
                "retained_raw_audio_count": 0,
                "retained_transcript_count": 0,
                "retained_prompt_count": 0,
                "retained_answer_count": 0,
                "retained_provider_body_count": 0,
                "sentinel_finding_count": 0,
            },
            "resources": {
                "orphan_task_count": 0,
                "file_descriptor_growth_count": 0,
                "queue_growth_count": 0,
            },
            "owner_decision": "keep",
        }
    )
    return canonical_bytes(evidence)


def _arguments(path: Path) -> list[str]:
    return [
        str(path),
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


def _write_evidence(path: Path, raw: bytes | None = None) -> None:
    path.write_bytes(_evidence_bytes() if raw is None else raw)
    path.chmod(0o600)


def test_verifier_reports_gate_qualified_but_never_physical_acceptance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)

    assert main(_arguments(path)) == 0
    assert capsys.readouterr().out == ("phase1-poc-evidence=gate-qualified-untrusted\n")


def test_verifier_rejects_untrusted_evidence_when_acceptance_is_required(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)

    with pytest.raises(SystemExit) as raised:
        main([*_arguments(path), "--require-accepted"])

    assert raised.value.code == 70
    assert capsys.readouterr().err == "phase1-poc-evidence-rejected\n"


def test_verifier_rejects_bound_digest_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)
    arguments = _arguments(path)
    arguments[-1] = "0" * 64

    with pytest.raises(SystemExit) as raised:
        main(arguments)

    assert raised.value.code == 70


def test_verifier_reports_gate_failure_without_leaking_failure_detail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = Phase1PocEvidenceV1.model_validate_json(_evidence_bytes())
    turns = list(document.turn_records)
    turns[0] = turns[0].model_copy(update={"duplicate_speech_count": 1})
    raw = canonical_bytes(document.model_copy(update={"turn_records": tuple(turns)}))
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path, raw)

    assert main(_arguments(path)) == 0
    assert capsys.readouterr().out == ("phase1-poc-evidence=not-qualified-untrusted\n")


def test_verifier_rejects_non_owner_only_evidence_file(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)
    path.chmod(0o644)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlink support required")
def test_verifier_rejects_symlinked_evidence_file(tmp_path: Path) -> None:
    target = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(target)
    link = tmp_path / "linked-evidence.json"
    link.symlink_to(target)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(link))

    assert raised.value.code == 70


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO support required")
def test_verifier_rejects_fifo_without_opening_it(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.fifo"
    os.mkfifo(path, mode=0o600)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70


def test_verifier_rejects_hardlinked_evidence_file(tmp_path: Path) -> None:
    target = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(target)
    link = tmp_path / "hardlinked-evidence.json"
    os.link(target, link)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(link))

    assert raised.value.code == 70


def test_verifier_rejects_oversized_evidence_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path, b"x" * 262_145)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70
