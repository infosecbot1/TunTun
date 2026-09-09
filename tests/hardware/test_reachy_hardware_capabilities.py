from __future__ import annotations

import os
from collections.abc import Mapping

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

_EXPECTED_HARDWARE_PROBE_UNAVAILABLE = (
    "Reachy hardware capability probing failed closed: task0_observation_unavailable"
)


def test_reachy_hardware_capability_probe_uses_canonical_task0_or_fails_closed() -> None:
    required = os.environ.get("TUNTUN_REQUIRE_REACHY_A05") == "1"
    try:
        capability = probe_reachy_hardware_capabilities(environ=os.environ)
    except ReachyHardwareNotAllowedError as error:
        if required:
            pytest.fail(str(error))
        pytest.skip(str(error))
    except ReachyHardwareProbeUnavailableError as error:
        if str(error) != _EXPECTED_HARDWARE_PROBE_UNAVAILABLE:
            pytest.fail("Reachy hardware capability probe failed with unexpected public reason")
        if required:
            pytest.fail(str(error))
        pytest.skip(str(error))

    assert type(capability) is ProbedCapability
    decision = decide_capability(capability)
    if decision.outcome is CapabilityOutcome.REJECTED:
        reason = (
            "Reachy hardware capability rejected: "
            f"rejections={tuple(decision.rejection_reasons)} "
            f"unknown={tuple(decision.unknown_facts)}"
        )
        if required:
            pytest.fail(reason)
        pytest.skip(reason)


def _not_allowed_probe(*, environ: Mapping[str, str]) -> ProbedCapability:
    raise ReachyHardwareNotAllowedError(
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 is required for Reachy hardware probing"
    )


def _unavailable_probe(*, environ: Mapping[str, str]) -> ProbedCapability:
    raise ReachyHardwareProbeUnavailableError(_EXPECTED_HARDWARE_PROBE_UNAVAILABLE)


@pytest.mark.parametrize(
    ("environ", "probe", "expected"),
    (
        ({}, _not_allowed_probe, "skip"),
        ({"TUNTUN_REQUIRE_REACHY_A05": "1"}, _not_allowed_probe, "fail"),
        ({"TUNTUN_ALLOW_REACHY_HARDWARE": "1"}, _unavailable_probe, "skip"),
        (
            {"TUNTUN_ALLOW_REACHY_HARDWARE": "1", "TUNTUN_REQUIRE_REACHY_A05": "1"},
            _unavailable_probe,
            "fail",
        ),
    ),
)
def test_reachy_hardware_required_mode_env_matrix(
    monkeypatch: pytest.MonkeyPatch,
    environ: Mapping[str, str],
    probe: object,
    expected: str,
) -> None:
    monkeypatch.delenv("TUNTUN_ALLOW_REACHY_HARDWARE", raising=False)
    monkeypatch.delenv("TUNTUN_REQUIRE_REACHY_A05", raising=False)
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setitem(globals(), "probe_reachy_hardware_capabilities", probe)

    try:
        test_reachy_hardware_capability_probe_uses_canonical_task0_or_fails_closed()
    except pytest.skip.Exception:
        observed = "skip"
    except pytest.fail.Exception:
        observed = "fail"
    else:
        observed = "pass"

    assert observed == expected
