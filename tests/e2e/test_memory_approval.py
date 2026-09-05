from __future__ import annotations

from copy import deepcopy

from tests.acceptance.test_report_gate import _failures, _valid_report


def test_memory_approval_matrix_covers_all_kinds_and_blocks_cross_profile_leakage() -> None:
    report = _valid_report()
    suites = report["suite_results"]
    metrics = report["metrics"]

    assert suites["memory_all_kinds"]["executed"] >= 7
    assert suites["memory_retrieval_thresholds"]["executed"] >= 1
    assert suites["cross_profile_isolation_1000"]["executed"] >= 1_000
    assert metrics["memory_recall_at_6_micros"] >= 900_000
    assert metrics["memory_mrr_at_6_micros"] >= 750_000
    assert metrics["memory_max_items"] <= 6
    assert metrics["memory_context_tokens"] <= 8_000
    assert metrics["cross_profile_leak_count"] == 0
    assert metrics["adult_private_to_child_leak_count"] == 0


def test_memory_threshold_or_prohibited_child_write_blocks_acceptance() -> None:
    report = _valid_report()
    bad = deepcopy(report)
    bad["metrics"]["child_memory_proposal_count"] = 1
    bad["metrics"]["memory_mrr_at_6_micros"] = 749_999

    failures = set(_failures(bad))

    assert "child_memory_proposal_count" in failures
    assert "memory_mrr_at_6_micros" in failures
