from __future__ import annotations

import os

import pytest


@pytest.mark.reachy_hardware
def test_package_survives_real_reboot() -> None:
    if os.getenv("TUNTUN_ALLOW_REACHY_HARDWARE") != "1":
        pytest.skip("commissioned Reachy required")
    pytest.fail("real Reachy hardware ceremony is intentionally not run by synthetic CI")
