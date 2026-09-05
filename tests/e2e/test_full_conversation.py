from __future__ import annotations

from tests.acceptance.test_report_gate import (
    _COMMIT,
    _SECURITY_HASH,
    _VERSION,
    _failures,
    _valid_report,
)


def test_full_conversation_acceptance_covers_language_privacy_restart_and_reachy() -> None:
    report = _valid_report()
    suites = report["suite_results"]
    metrics = report["metrics"]

    assert suites["bilingual_persona_240"]["executed"] >= 240
    assert suites["privacy_interrupt_all_states"]["executed"] >= 1
    assert suites["restart_disconnect_all_states"]["executed"] >= 1
    assert suites["no_prewake_cloud_bytes"]["executed"] >= 1
    assert metrics["language_follow_rate_micros"] >= 950_000
    assert metrics["stop_privacy_p95_ms"] <= 250
    assert metrics["wake_ack_p95_ms"] <= 500
    assert metrics["real_provider_call_count"] == 0
    assert metrics["real_hardware_call_count"] == 0
    assert not _failures(report)
    assert report["candidate"]["version"] == _VERSION
    assert report["candidate"]["commit"] == _COMMIT
    assert report["security_evidence_sha256"] == _SECURITY_HASH
