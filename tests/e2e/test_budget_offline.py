from __future__ import annotations

from copy import deepcopy

from tests.acceptance.test_report_gate import _failures, _valid_report


def test_budget_provider_offline_and_failure_paths_have_zero_unauthorized_egress() -> None:
    report = _valid_report()
    suites = report["suite_results"]
    metrics = report["metrics"]

    assert suites["budget_boundaries_singapore"]["executed"] >= 1
    assert suites["provider_consent_revoke"]["executed"] >= 1
    assert suites["offline_commands_zero_cloud"]["executed"] >= 1
    assert metrics["unauthorized_egress_count"] == 0
    assert metrics["retained_raw_content_count"] == 0
    assert metrics["hard_budget_exact_limit_allowed"] == 1
    assert metrics["offline_cloud_call_count"] == 0


def test_offline_cloud_or_raw_retention_blocks_acceptance() -> None:
    report = _valid_report()
    bad = deepcopy(report)
    bad["metrics"]["offline_cloud_call_count"] = 1
    bad["metrics"]["retained_raw_content_count"] = 1
    bad["metrics"]["hard_budget_exact_limit_allowed"] = 0

    failures = set(_failures(bad))

    assert "offline_cloud_call_count" in failures
    assert "retained_raw_content_count" in failures
    assert "hard_budget_exact_limit_allowed" in failures
