from __future__ import annotations

import json
from pathlib import Path


def test_signed_reachy_service_row_matches_managed_app_and_firewall_bundle() -> None:
    row = json.loads(Path("ops/services/phase1-reachy-edge.v1.json").read_text())

    assert row["service_family_id"] == "phase1-reachy-edge.v1"
    assert row["target_kind"] == "reachy_managed_app"
    assert row["managed_app_id"] == "com.tuntun.edge"
    assert row["systemd_units"] == [
        "tuntun-reachy-firewall-baseline.service",
        "tuntun-reachy-firewall.service",
    ]
    assert "tuntun-edge.service" not in row["packaged_paths"]
    assert row["entrypoint_first_effect"] == "require_current_boot_receipt"
    assert row["artifact_roles"] == [
        "reachy_package",
        "reachy_package_sha256",
        "reachy_package_manifest",
    ]
    assert not any("systemd/" in path for path in row["packaged_paths"])
    assert all(Path(path).exists() for path in row["packaged_paths"])
    assert "production_firewall_unit_runtime" in row["fail_closed_deferred_slices"]


def test_reachy_service_row_preserves_and_removes_exact_state_sets() -> None:
    row = json.loads(Path("ops/services/phase1-reachy-edge.v1.json").read_text())

    assert set(row["preserved_state"]) == {
        "reachy_commissioning",
        "tls_signing_hmac_keys",
        "household_pairing",
        "non_tuntun_managed_app_state",
        "unrelated_assistant_apps_and_hooks",
    }
    assert set(row["removed_state"]) == {
        "managed_code",
        "current_link",
        "install_journals",
        "recovery_helper",
    }
