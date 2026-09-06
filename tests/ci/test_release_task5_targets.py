from __future__ import annotations

import re
from pathlib import Path

from scripts.collect_release_evidence import REQUIRED_PREFIXES

ROOT = Path(__file__).resolve().parents[2]


def _make_target_body(name: str) -> str:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}:\n(?P<body>(?:\t.*\n)+)", text, re.MULTILINE)
    assert match is not None, name
    return match.group("body")


def test_release_make_targets_run_production_ceremony_not_pytest_only() -> None:
    qualify = _make_target_body("qualify-release-artifacts")
    verify = _make_target_body("verify-release-evidence")

    assert "scripts/run_release_ceremony.py qualify" in qualify
    assert "dist/release-candidate" in qualify
    assert "uv run pytest" not in qualify
    assert "scripts/run_release_ceremony.py verify" in verify
    assert "dist/release-candidate" in verify
    assert "uv run pytest" not in verify


def test_checked_in_security_targets_execute_every_required_release_gate() -> None:
    security_targets = "\n".join(
        _make_target_body(name)
        for name in (
            "security-scan",
            "model-manifest-check",
            "sbom",
            "license-check",
            "listener-scan",
            "egress-scan",
            "fuzz",
        )
    )

    for required in REQUIRED_PREFIXES:
        assert required in security_targets
    assert "scripts/scan_network_surface.py" in security_targets
    assert "uv run pytest tests/property" in security_targets
