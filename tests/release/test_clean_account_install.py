from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).parents[2]


def test_clean_account_simulator_quickstart_is_secret_free() -> None:
    quickstart = (ROOT / "docs/operations/quickstart-simulator.md").read_text(encoding="utf-8")
    lowered = quickstart.lower()

    assert "env -i" in quickstart
    assert 'home="$clean_home"' in lowered
    assert "tuntun_simulator=1" in lowered
    assert "no provider api key" in lowered
    assert "no keychain item" in lowered
    assert "no reachy hardware" in lowered
    assert "network access is not required" in lowered
    assert "clean-account evidence" in lowered


def test_clean_account_instructions_do_not_depend_on_current_user_secrets() -> None:
    quickstart = (ROOT / "docs/operations/quickstart-simulator.md").read_text(encoding="utf-8")
    forbidden = (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GITHUB_TOKEN",
        "TUNTUN_RELEASE_OWNER_PASSKEY",
    )

    for name in forbidden:
        assert name not in quickstart
        assert name not in os.environ or f"${name}" not in quickstart
