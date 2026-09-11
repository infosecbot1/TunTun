from __future__ import annotations

import os

import pytest

pytestmark = [
    pytest.mark.reachy_hardware,
    pytest.mark.skipif(
        os.environ.get("TUNTUN_ALLOW_REACHY_HARDWARE") != "1"
        or os.environ.get("TUNTUN_PHASE1_POC_HARDWARE") != "1"
        or os.environ.get("TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES") != "1",
        reason="physical Phase 1 POC harness requires explicit hardware opt-in",
    ),
]


def test_phase1_poc_real_physical_harness_requires_trusted_collector() -> None:
    pytest.fail(
        "trusted Task 14 physical collector is not wired in this offline-authored slice; "
        "refusing to touch hardware or mint evidence"
    )
