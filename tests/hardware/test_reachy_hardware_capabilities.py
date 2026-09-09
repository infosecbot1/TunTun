from __future__ import annotations

import os

import pytest
from tuntun_edge.reachy.probe import (
    ReachyHardwareNotAllowedError,
    ReachyHardwareProbeUnavailableError,
    probe_reachy_hardware_capabilities,
)

pytestmark = pytest.mark.reachy_hardware


def test_reachy_hardware_capability_probe_fails_closed_until_canonical_task0_exists() -> None:
    try:
        probe_reachy_hardware_capabilities(environ=os.environ)
    except ReachyHardwareNotAllowedError as error:
        pytest.skip(str(error))
    except ReachyHardwareProbeUnavailableError as error:
        assert "canonical_task0_evidence_unavailable" in str(error)
        return

    pytest.fail("physical Reachy capability probing must be implemented through canonical Task0")
