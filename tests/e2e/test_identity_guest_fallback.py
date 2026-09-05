from __future__ import annotations

from copy import deepcopy

from tests.acceptance.test_report_gate import _failures, _valid_report


def test_unknown_conflicting_or_anonymous_identity_resolves_to_guest_without_personalization() -> (
    None
):
    report = _valid_report()
    suites = report["suite_results"]
    metrics = report["metrics"]

    assert suites["guest_ambiguity"]["executed"] >= 1
    assert suites["identity_presentation_attacks"]["executed"] >= 1
    assert metrics["identity_genuine_accept_rate_micros"] >= 900_000
    assert metrics["identity_false_personalization_count"] == 0
    assert metrics["guest_private_memory_retrieval_count"] == 0
    assert metrics["prohibited_biometric_export_count"] == 0


def test_false_personalization_or_biometric_leakage_blocks_acceptance() -> None:
    report = _valid_report()
    bad = deepcopy(report)
    bad["metrics"]["identity_false_personalization_count"] = 1
    bad["metrics"]["prohibited_biometric_export_count"] = 1

    failures = set(_failures(bad))

    assert "identity_false_personalization_count" in failures
    assert "prohibited_biometric_export_count" in failures
