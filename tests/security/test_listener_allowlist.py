from __future__ import annotations

from tuntun_core.deploy.preflight import ResolvedInterface, verify_listeners


def test_wildcard_public_and_wrong_interface_fail() -> None:
    interface = ResolvedInterface("en0", "192.168.50.10")
    rows = (
        ("127.0.0.1", 8787),
        ("192.168.50.10", 7443),
        ("0.0.0.0", 8443),
        ("[::]", 7443),
        ("203.0.113.7", 7443),
    )

    assert verify_listeners(rows, interface, True) == (
        "listener:0.0.0.0:8443",
        "listener:[::]:7443",
        "listener:203.0.113.7:7443",
    )
