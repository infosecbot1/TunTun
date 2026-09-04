from __future__ import annotations

import os
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.services.poc.reachy_evidence import ReachyA05EvidenceV1

from scripts.verify_reachy_a05_evidence import main

SOURCE_COMMIT = "a" * 40
BUNDLE_SHA256 = "b" * 64


def _partial_evidence_bytes() -> bytes:
    evidence = ReachyA05EvidenceV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-result.v1",
            "source_commit": SOURCE_COMMIT,
            "capability_report_sha256": "c" * 64,
            "commissioning_state_sha256": "d" * 64,
            "bundle_sha256": BUNDLE_SHA256,
            "runtime_inventory_sha256": "e" * 64,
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
            ]
        )
        == 0
    )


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
            ]
        )

    assert raised.value.code == 70
