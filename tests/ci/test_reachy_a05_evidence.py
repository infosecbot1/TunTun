from __future__ import annotations

import json
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.services.poc.reachy_evidence import (
    ReachyA05EvidenceError,
    ReachyA05EvidenceV1,
    ReachyA05StopRecordV1,
    ReachyA05StopStatisticsV1,
    render_result_schema,
    verify_reachy_a05_evidence,
)

SOURCE_COMMIT = "a" * 40
BUNDLE_SHA256 = "b" * 64
RUNTIME_SHA256 = "c" * 64
CAPABILITY_SHA256 = "d" * 64
COMMISSIONING_SHA256 = "e" * 64
ACTIVE_STATE_GENERATION = 12


def _partial_evidence(**updates: object) -> ReachyA05EvidenceV1:
    values: dict[str, object] = {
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
    values.update(updates)
    return ReachyA05EvidenceV1.model_validate(values)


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


def test_partial_evidence_verifies_without_accepting_physical_gate() -> None:
    result = verify_reachy_a05_evidence(
        canonical_bytes(_partial_evidence()),
        expected_source_commit=SOURCE_COMMIT,
        expected_bundle_sha256=BUNDLE_SHA256,
        expected_capability_report_sha256=CAPABILITY_SHA256,
        expected_commissioning_state_sha256=COMMISSIONING_SHA256,
        expected_runtime_inventory_sha256=RUNTIME_SHA256,
    )

    assert result.source_matches is True
    assert result.physical_ready is False
    assert result.complete is False
    assert result.missing_gates == (
        "active_state_generation",
        "media_eof",
        "core_abort",
        "terminal_cancel",
        "local_cancel",
        "twenty_stop_records",
        "language_english",
        "language_hindi",
        "language_hinglish",
        "live_cloud",
        "removal",
        "decommission",
        "daemon_health",
    )


def test_require_physical_rejects_skipped_or_missing_hardware_facts() -> None:
    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(
            canonical_bytes(_partial_evidence()),
            expected_source_commit=SOURCE_COMMIT,
            expected_bundle_sha256=BUNDLE_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            require_physical=True,
        )


def test_complete_evidence_requires_recomputed_statistics_and_closed_statuses() -> None:
    records = _passed_stop_records()
    complete = _partial_evidence(
        media_eof="passed",
        core_abort="passed",
        terminal_cancel="passed",
        local_cancel="passed",
        stop_records=records,
        stop_statistics=ReachyA05StopStatisticsV1.from_records(records),
        language_outcomes={"english": "passed", "hindi": "passed", "hinglish": "passed"},
        live_cloud="passed",
        removal="passed",
        decommission="passed",
        daemon_health="passed",
        active_state_generation=ACTIVE_STATE_GENERATION,
        limitations=[],
    )

    result = verify_reachy_a05_evidence(
        canonical_bytes(complete),
        expected_source_commit=SOURCE_COMMIT,
        expected_bundle_sha256=BUNDLE_SHA256,
        expected_capability_report_sha256=CAPABILITY_SHA256,
        expected_commissioning_state_sha256=COMMISSIONING_SHA256,
        expected_runtime_inventory_sha256=RUNTIME_SHA256,
        expected_active_state_generation=ACTIVE_STATE_GENERATION,
        require_complete=True,
    )

    assert result.physical_ready is True
    assert result.complete is True
    assert result.stop_statistics == ReachyA05StopStatisticsV1.from_records(records)

    tampered = complete.model_copy(
        update={
            "stop_statistics": ReachyA05StopStatisticsV1.model_validate(
                {"min_ms": 41, "median_ms": 50, "p95_ms": 59, "max_ms": 999}
            )
        }
    )
    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(
            canonical_bytes(tampered),
            expected_source_commit=SOURCE_COMMIT,
            expected_bundle_sha256=BUNDLE_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_active_state_generation=ACTIVE_STATE_GENERATION,
            require_complete=True,
        )


@pytest.mark.parametrize(
    ("expected_field", "expected_value"),
    (
        ("expected_capability_report_sha256", "0" * 64),
        ("expected_commissioning_state_sha256", "1" * 64),
        ("expected_runtime_inventory_sha256", "2" * 64),
    ),
)
def test_evidence_rejects_bound_digest_mismatches(
    expected_field: str,
    expected_value: str,
) -> None:
    kwargs = {
        "expected_source_commit": SOURCE_COMMIT,
        "expected_bundle_sha256": BUNDLE_SHA256,
        "expected_capability_report_sha256": CAPABILITY_SHA256,
        "expected_commissioning_state_sha256": COMMISSIONING_SHA256,
        "expected_runtime_inventory_sha256": RUNTIME_SHA256,
        expected_field: expected_value,
    }

    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(canonical_bytes(_partial_evidence()), **kwargs)


def test_complete_evidence_requires_active_state_generation_binding() -> None:
    records = _passed_stop_records()
    complete_without_generation = _partial_evidence(
        media_eof="passed",
        core_abort="passed",
        terminal_cancel="passed",
        local_cancel="passed",
        stop_records=records,
        stop_statistics=ReachyA05StopStatisticsV1.from_records(records),
        language_outcomes={"english": "passed", "hindi": "passed", "hinglish": "passed"},
        live_cloud="passed",
        removal="passed",
        decommission="passed",
        daemon_health="passed",
        limitations=[],
    )
    complete_wrong_generation = complete_without_generation.model_copy(
        update={"active_state_generation": ACTIVE_STATE_GENERATION + 1}
    )
    kwargs = {
        "expected_source_commit": SOURCE_COMMIT,
        "expected_bundle_sha256": BUNDLE_SHA256,
        "expected_capability_report_sha256": CAPABILITY_SHA256,
        "expected_commissioning_state_sha256": COMMISSIONING_SHA256,
        "expected_runtime_inventory_sha256": RUNTIME_SHA256,
        "expected_active_state_generation": ACTIVE_STATE_GENERATION,
        "require_complete": True,
    }

    for evidence in (complete_without_generation, complete_wrong_generation):
        with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
            verify_reachy_a05_evidence(canonical_bytes(evidence), **kwargs)


@pytest.mark.parametrize(
    "limitation",
    (
        "physical_gate_not_run",
        "live_cloud_gate_not_run",
        "removal_pending",
        "decommission_pending",
    ),
)
def test_complete_evidence_rejects_pending_or_not_run_limitations(limitation: str) -> None:
    records = _passed_stop_records()
    contradictory = _partial_evidence(
        media_eof="passed",
        core_abort="passed",
        terminal_cancel="passed",
        local_cancel="passed",
        stop_records=records,
        stop_statistics=ReachyA05StopStatisticsV1.from_records(records),
        language_outcomes={"english": "passed", "hindi": "passed", "hinglish": "passed"},
        live_cloud="passed",
        removal="passed",
        decommission="passed",
        daemon_health="passed",
        active_state_generation=ACTIVE_STATE_GENERATION,
        limitations=[limitation],
    )

    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(
            canonical_bytes(contradictory),
            expected_source_commit=SOURCE_COMMIT,
            expected_bundle_sha256=BUNDLE_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_active_state_generation=ACTIVE_STATE_GENERATION,
            require_complete=True,
        )


def test_evidence_rejects_private_identifiers_and_free_form_fields() -> None:
    raw = json.loads(canonical_bytes(_partial_evidence()))
    raw["hostname"] = "reachy-private-host"

    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(
            json.dumps(raw, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            expected_source_commit=SOURCE_COMMIT,
            expected_bundle_sha256=BUNDLE_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
        )


def test_evidence_rejects_unbounded_limitations() -> None:
    raw = json.loads(canonical_bytes(_partial_evidence()))
    raw["limitations"] = ["physical_gate_not_run"] * 9

    with pytest.raises(ReachyA05EvidenceError, match="^reachy-a05-evidence-rejected$"):
        verify_reachy_a05_evidence(
            json.dumps(raw, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            expected_source_commit=SOURCE_COMMIT,
            expected_bundle_sha256=BUNDLE_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
        )


def test_result_schema_file_matches_renderer() -> None:
    assert (
        Path("docs/evidence/reachy-a05-result.schema.json").read_bytes() == render_result_schema()
    )
