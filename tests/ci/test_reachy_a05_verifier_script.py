from __future__ import annotations

import os
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.services.poc.reachy_evidence import (
    ReachyA05EvidenceV1,
    ReachyA05StopRecordV1,
    ReachyA05StopStatisticsV1,
)

from scripts.verify_reachy_a05_evidence import main

SOURCE_COMMIT = "a" * 40
BUNDLE_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
ACTIVE_STATE_GENERATION = 12


def _partial_evidence_bytes() -> bytes:
    evidence = ReachyA05EvidenceV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-result.v1",
            "source_commit": SOURCE_COMMIT,
            "capability_report_sha256": CAPABILITY_SHA256,
            "commissioning_state_sha256": COMMISSIONING_SHA256,
            "bundle_sha256": BUNDLE_SHA256,
            "runtime_inventory_sha256": RUNTIME_SHA256,
            "active_state_generation": None,
            "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE,
            "media_eof": "not_run",
            "core_abort": "not_run",
            "terminal_cancel": "not_run",
            "local_cancel": "not_run",
            "stop_records": [],
            "stop_statistics": None,
            "language_outcomes": {
                "english": "not_run",
                "hindi": "not_run",
                "hinglish": "not_run",
            },
            "live_cloud": "not_run",
            "removal": "not_run",
            "decommission": "not_run",
            "daemon_health": "not_run",
            "limitations": ["physical_gate_not_run"],
        }
    )
    return canonical_bytes(evidence)


def _passed_stop_records() -> tuple[ReachyA05StopRecordV1, ...]:
    return tuple(
        ReachyA05StopRecordV1.model_validate(
            {
                "trial_index": index,
                "latency_ms": latency,
                "new_capture_rejected": True,
                "recording_stopped": True,
                "playback_stopped": True,
                "motion_stopped": True,
                "audio_reactive_disabled": True,
                "owned_buffers_cleared": True,
                "receipt_sent": True,
                "acknowledged": True,
            }
        )
        for index, latency in enumerate(range(41, 61), start=1)
    )


def _complete_evidence_bytes(*, active_state_generation: int) -> bytes:
    records = _passed_stop_records()
    evidence = ReachyA05EvidenceV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-result.v1",
            "source_commit": SOURCE_COMMIT,
            "capability_report_sha256": CAPABILITY_SHA256,
            "commissioning_state_sha256": COMMISSIONING_SHA256,
            "bundle_sha256": BUNDLE_SHA256,
            "runtime_inventory_sha256": RUNTIME_SHA256,
            "active_state_generation": active_state_generation,
            "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE,
            "media_eof": "passed",
            "core_abort": "passed",
            "terminal_cancel": "passed",
            "local_cancel": "passed",
            "stop_records": records,
            "stop_statistics": ReachyA05StopStatisticsV1.from_records(records),
            "language_outcomes": {
                "english": "passed",
                "hindi": "passed",
                "hinglish": "passed",
            },
            "live_cloud": "passed",
            "removal": "passed",
            "decommission": "passed",
            "daemon_health": "passed",
            "limitations": [],
        }
    )
    return canonical_bytes(evidence)


def test_verifier_script_reports_partial_without_accepting_completion(tmp_path: Path) -> None:
    path = tmp_path / "reachy-a05-result.json"
    path.write_bytes(_partial_evidence_bytes())
    path.chmod(0o600)

    assert (
        main(
            [
                str(path),
                "--expected-source-commit",
                SOURCE_COMMIT,
                "--expected-bundle-sha256",
                BUNDLE_SHA256,
                "--expected-capability-report-sha256",
                CAPABILITY_SHA256,
                "--expected-commissioning-state-sha256",
                COMMISSIONING_SHA256,
                "--expected-runtime-inventory-sha256",
                RUNTIME_SHA256,
            ]
        )
        == 0
    )


def test_verifier_script_rejects_bound_digest_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "reachy-a05-result.json"
    path.write_bytes(_partial_evidence_bytes())
    path.chmod(0o600)

    with pytest.raises(SystemExit) as raised:
        main(
            [
                str(path),
                "--expected-source-commit",
                SOURCE_COMMIT,
                "--expected-bundle-sha256",
                BUNDLE_SHA256,
                "--expected-capability-report-sha256",
                CAPABILITY_SHA256,
                "--expected-commissioning-state-sha256",
                COMMISSIONING_SHA256,
                "--expected-runtime-inventory-sha256",
                "0" * 64,
            ]
        )

    assert raised.value.code == 70


def test_verifier_script_rejects_active_generation_mismatch_for_complete(
    tmp_path: Path,
) -> None:
    path = tmp_path / "reachy-a05-result.json"
    path.write_bytes(_complete_evidence_bytes(active_state_generation=ACTIVE_STATE_GENERATION))
    path.chmod(0o600)

    with pytest.raises(SystemExit) as raised:
        main(
            [
                str(path),
                "--expected-source-commit",
                SOURCE_COMMIT,
                "--expected-bundle-sha256",
                BUNDLE_SHA256,
                "--expected-capability-report-sha256",
                CAPABILITY_SHA256,
                "--expected-commissioning-state-sha256",
                COMMISSIONING_SHA256,
                "--expected-runtime-inventory-sha256",
                RUNTIME_SHA256,
                "--expected-active-state-generation",
                str(ACTIVE_STATE_GENERATION + 1),
                "--require-complete",
            ]
        )

    assert raised.value.code == 70


def test_verifier_script_rejects_non_owner_only_evidence_file(tmp_path: Path) -> None:
    path = tmp_path / "reachy-a05-result.json"
    path.write_bytes(_partial_evidence_bytes())
    path.chmod(0o644)

    with pytest.raises(SystemExit) as raised:
        main(
            [
                str(path),
                "--expected-source-commit",
                SOURCE_COMMIT,
                "--expected-bundle-sha256",
                BUNDLE_SHA256,
                "--expected-capability-report-sha256",
                CAPABILITY_SHA256,
                "--expected-commissioning-state-sha256",
                COMMISSIONING_SHA256,
                "--expected-runtime-inventory-sha256",
                RUNTIME_SHA256,
            ]
        )

    assert raised.value.code == 70


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlink support required")
def test_verifier_script_rejects_symlinked_evidence_file(tmp_path: Path) -> None:
    target = tmp_path / "reachy-a05-result.json"
    target.write_bytes(_partial_evidence_bytes())
    target.chmod(0o600)
    link = tmp_path / "linked-result.json"
    link.symlink_to(target)

    with pytest.raises(SystemExit) as raised:
        main(
            [
                str(link),
                "--expected-source-commit",
                SOURCE_COMMIT,
                "--expected-bundle-sha256",
                BUNDLE_SHA256,
                "--expected-capability-report-sha256",
                CAPABILITY_SHA256,
                "--expected-commissioning-state-sha256",
                COMMISSIONING_SHA256,
                "--expected-runtime-inventory-sha256",
                RUNTIME_SHA256,
            ]
        )

    assert raised.value.code == 70
