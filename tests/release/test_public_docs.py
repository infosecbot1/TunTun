from __future__ import annotations

from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).parents[2]
APACHE_2_LICENSE_SHA256 = "41e65d5716ce3f57ea097150bad652449fca1bb074de9043dc0b9c05a76b7688"


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8").lower()


def test_privacy_limits_and_simulator_are_explicit() -> None:
    privacy = _read("PRIVACY.md")
    readme = _read("README.md")

    assert "software privacy is not a physical microphone disconnect" in privacy
    assert "store=false is not contractual zero data retention" in privacy
    assert "biometrics provide personalization evidence, not sensitive authorization" in privacy
    assert "qwen is disabled by default" in privacy
    assert "make bootstrap" in readme
    assert "make check" in readme
    assert "simulator" in readme


def test_public_docs_state_preview_limits_without_publication_claim() -> None:
    security = _read("SECURITY.md")
    quickstart = _read("docs/operations/quickstart-simulator.md")
    overview = _read("docs/architecture/overview.md")
    readme = _read("README.md")

    assert "private vulnerability reports" in security
    assert "no conversation content in security reports" in security
    assert "phase 1-only standalone preview" in overview
    assert "production p1r0 remains deferred" in overview
    assert "tuntun_simulator=1" in quickstart
    assert "no provider api key" in quickstart
    assert "no reachy hardware" in quickstart
    assert "published release" not in quickstart
    assert "contains the phase 1 runtime implementation" in readme
    assert "does not yet contain the production runtime" not in readme
    assert "has not completed owner-local physical qualification" in readme
    assert "no phase 1 beta has been published" in readme


def test_license_and_notice_are_apache_only_and_exclude_weights() -> None:
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    notice = _read("NOTICE")

    assert license_text.startswith("Apache License\n                           Version 2.0")
    assert "mit license" not in license_text.lower()
    assert "model weights are not distributed in this repository" in notice
    assert "governed downloads" in notice


def test_license_is_complete_canonical_apache_2_text() -> None:
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    normalized = " ".join(license_text.split())

    assert sha256(license_text.encode("utf-8")).hexdigest() == APACHE_2_LICENSE_SHA256
    assert "APPENDIX: How to apply the Apache License to your work." in license_text
    assert "If You institute patent litigation against any entity" in normalized
    assert "then any patent licenses granted to You under this License" in normalized
    assert "including, without limitation, any warranties or conditions" in normalized
