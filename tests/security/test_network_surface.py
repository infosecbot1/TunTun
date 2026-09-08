from __future__ import annotations

import pytest

from scripts.security_gate import reconcile_listeners


def test_physical_listener_set_is_exact() -> None:
    observed = {"127.0.0.1:8787", "192.168.50.10:7443"}

    assert (
        reconcile_listeners(
            observed,
            resolved_interface="192.168.50.10",
            lan_console=False,
        )
        == ()
    )
    assert reconcile_listeners(
        observed | {"0.0.0.0:7443"},
        resolved_interface="192.168.50.10",
        lan_console=False,
    ) == ("0.0.0.0:7443",)


def test_lan_console_is_allowed_only_on_the_resolved_private_interface() -> None:
    observed = {
        "127.0.0.1:8787",
        "192.168.50.10:7443",
        "192.168.50.10:8443",
        "192.168.50.11:8443",
    }

    assert reconcile_listeners(
        observed,
        resolved_interface="192.168.50.10",
        lan_console=True,
    ) == ("192.168.50.11:8443",)


def test_missing_required_listener_is_a_surface_mismatch() -> None:
    assert reconcile_listeners(
        {"127.0.0.1:8787"},
        resolved_interface="192.168.50.10",
        lan_console=False,
    ) == ("192.168.50.10:7443",)


@pytest.mark.parametrize("interface", ["127.0.0.1", "0.0.0.0", "8.8.8.8", "::1", "host"])
def test_listener_reconciliation_rejects_non_private_interface(interface: str) -> None:
    with pytest.raises(ValueError):
        reconcile_listeners(set(), resolved_interface=interface, lan_console=False)


def test_listener_reconciliation_rejects_noncanonical_observations() -> None:
    with pytest.raises(ValueError):
        reconcile_listeners(
            {"192.168.50.10:07443"},
            resolved_interface="192.168.50.10",
            lan_console=False,
        )


@pytest.mark.parametrize(
    "observed",
    [
        ("127.0.0.1:8787",),
        {"127.0.0.1:8787", 1},
    ],
)
def test_listener_reconciliation_rejects_non_set_or_non_text_observations(
    observed: object,
) -> None:
    with pytest.raises(TypeError, match="exact string set"):
        reconcile_listeners(  # type: ignore[arg-type]
            observed,
            resolved_interface="192.168.50.10",
            lan_console=False,
        )


@pytest.mark.parametrize(
    ("resolved_interface", "lan_console"),
    [(1, False), ("192.168.50.10", 1)],
)
def test_listener_reconciliation_rejects_configuration_type_confusion(
    resolved_interface: object,
    lan_console: object,
) -> None:
    with pytest.raises(TypeError, match="listener reconciliation input"):
        reconcile_listeners(  # type: ignore[arg-type]
            set(),
            resolved_interface=resolved_interface,
            lan_console=lan_console,
        )
