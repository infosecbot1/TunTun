from __future__ import annotations

import os

import pytest
from tuntun_edge.diagnostics.capability import (
    CapabilityOutcome,
    ProbedCapability,
    decide_capability,
)
from tuntun_edge.reachy.probe import (
    ReachyHardwareNotAllowedError,
    ReachyHardwareProbeUnavailableError,
    probe_reachy_hardware_capabilities,
)

pytestmark = pytest.mark.reachy_hardware


def test_reachy_hardware_capability_probe_uses_canonical_task0_or_fails_closed() -> None:
    try:
        capability = probe_reachy_hardware_capabilities(environ=os.environ)
    except ReachyHardwareNotAllowedError as error:
        pytest.skip(str(error))
    except ReachyHardwareProbeUnavailableError as error:
        if os.environ.get("TUNTUN_REQUIRE_REACHY_A05") == "1":
            pytest.fail(str(error))
        assert str(error) == (
            "Reachy hardware capability probing failed closed: task0_observation_unavailable"
        )
        return

    assert type(capability) is ProbedCapability
    decision = decide_capability(capability)
    if os.environ.get("TUNTUN_REQUIRE_REACHY_A05") == "1":
        assert decision.outcome is not CapabilityOutcome.REJECTED
