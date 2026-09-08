from __future__ import annotations

import pytest

from scripts.security_gate import reconcile_egress


def test_startup_has_zero_egress_and_explicit_flows_are_allowlisted() -> None:
    assert reconcile_egress("startup", ()) == ()
    provider = ("api.openai.com:443",)
    assert reconcile_egress("provider_turn", provider) == ()
    assert reconcile_egress(
        "provider_turn",
        provider + ("telemetry.example:443",),
    ) == ("telemetry.example:443",)


def test_model_install_has_one_phase_specific_endpoint() -> None:
    assert reconcile_egress("model_install", ("alphacephei.com:443",)) == ()
    assert reconcile_egress("startup", ("alphacephei.com:443",)) == ("alphacephei.com:443",)


def test_unknown_phase_and_qwen_endpoint_fail_closed() -> None:
    with pytest.raises(ValueError, match="unknown egress phase"):
        reconcile_egress("unknown", ())
    with pytest.raises(ValueError, match="unknown egress phase"):
        reconcile_egress("unknown", ("api.openai.com:443",))
    assert reconcile_egress(
        "provider_turn",
        ("workspace.ap-southeast-1.maas.aliyuncs.com:443",),
    ) == ("workspace.ap-southeast-1.maas.aliyuncs.com:443",)


@pytest.mark.parametrize(
    "endpoint",
    ["https://api.openai.com", "api.openai.com", "API.OPENAI.COM:443", "api.openai.com:0443"],
)
def test_egress_reconciliation_rejects_noncanonical_endpoints(endpoint: str) -> None:
    with pytest.raises(ValueError):
        reconcile_egress("provider_turn", (endpoint,))


@pytest.mark.parametrize("phase", ["", 1])
def test_egress_reconciliation_rejects_empty_or_non_text_phase(phase: object) -> None:
    with pytest.raises(TypeError, match="nonempty string"):
        reconcile_egress(phase, ())  # type: ignore[arg-type]


@pytest.mark.parametrize("observed", [["api.openai.com:443"], (1,)])
def test_egress_reconciliation_rejects_non_tuple_or_non_text_observations(
    observed: object,
) -> None:
    with pytest.raises(TypeError, match="exact string tuple"):
        reconcile_egress("provider_turn", observed)  # type: ignore[arg-type]


def test_egress_reconciliation_rejects_duplicate_and_invalid_numeric_endpoints() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        reconcile_egress(
            "provider_turn",
            ("api.openai.com:443", "api.openai.com:443"),
        )
    for endpoint in ("api.openai.com:65536", "999.1.1.1:443"):
        with pytest.raises(ValueError, match="invalid observed endpoint"):
            reconcile_egress("provider_turn", (endpoint,))
