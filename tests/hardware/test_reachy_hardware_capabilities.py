from __future__ import annotations

import os

import pytest
from tuntun_edge.reachy.probe import (
    probe_reachy_hardware_capabilities,
)

pytestmark = pytest.mark.reachy_hardware


def test_reachy_hardware_capability_probe_is_explicitly_enabled() -> None:
    if os.environ.get("TUNTUN_ALLOW_REACHY_HARDWARE") != "1":
        pytest.skip("TUNTUN_ALLOW_REACHY_HARDWARE=1 is required for physical Reachy tests")

    report = probe_reachy_hardware_capabilities()

    assert report.source == "hardware"
    assert report.native_capture_media.evidence_basis == "physical_observed"
    assert report.native_playback_media.evidence_basis == "physical_observed"
    assert report.competing_controller_detectable is True
    assert report.stop_during_playback_tested is True
