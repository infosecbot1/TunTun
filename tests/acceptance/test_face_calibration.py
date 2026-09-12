# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from typing import Any

import pytest
from tuntun_core.services.identity.face_enrollment import FaceCalibrationReport


def test_face_calibration_gate_stays_blocked_without_acceptance_evidence() -> None:
    report = FaceCalibrationReport.blocked_unaccepted()

    assert report.production_ready is False
    assert report.activation == "blocked_owner_acceptance"
    assert report.contains_raw_media is False
    assert report.comparison_count == 0
    assert report.false_personalizations is None
    assert report.accepted_quality_genuine_rate is None


def test_face_calibration_report_validates_exact_types_and_ranges() -> None:
    invalid_values = (
        {"comparison_count": True},
        {"comparison_count": -1},
        {"false_personalizations": True},
        {"false_personalizations": -1},
        {"accepted_quality_genuine_rate": 1.01},
        {"printed_face_attacks_accepted": -1},
        {"screen_face_attacks_accepted": True},
        {"injected_frame_attacks_accepted": -1},
        {"contains_raw_media": 0},
        {"activation": "ready"},
    )

    for update in invalid_values:
        values: dict[str, Any] = {
            "activation": "blocked_owner_acceptance",
            "comparison_count": 0,
            "false_personalizations": None,
            "accepted_quality_genuine_rate": None,
            "printed_face_attacks_accepted": None,
            "screen_face_attacks_accepted": None,
            "injected_frame_attacks_accepted": None,
            "contains_raw_media": False,
        }
        values.update(update)
        with pytest.raises(ValueError, match="face_calibration_report_invalid"):
            FaceCalibrationReport(**values)


def test_face_calibration_gate_requires_zero_false_personalizations_and_genuine_rate() -> None:
    report = FaceCalibrationReport(
        activation="blocked_owner_acceptance",
        comparison_count=500,
        false_personalizations=0,
        accepted_quality_genuine_rate=0.90,
        printed_face_attacks_accepted=0,
        screen_face_attacks_accepted=0,
        injected_frame_attacks_accepted=0,
        contains_raw_media=False,
    )

    assert report.production_ready is False
