from __future__ import annotations

import ast
from pathlib import Path

import pytest
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.cli.commands.talk import (
    TalkModeError,
    exact_mode_matrix,
    validate_talk_mode,
)


def test_task5_mode_matrix_exposes_only_fake_over_simulated() -> None:
    assert exact_mode_matrix() == {
        ("fake", "simulated"): {
            "available": True,
            "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE.value,
            "status": "task5_fake_simulated_only",
        },
        ("fake", "ssh"): {
            "available": False,
            "input_mode": None,
            "status": "reachy_hardware_deferred_to_task7",
        },
        ("live-cloud", "simulated"): {
            "available": False,
            "input_mode": None,
            "status": "cloud_gate_deferred_to_task6",
        },
        ("live-cloud", "ssh"): {
            "available": False,
            "input_mode": None,
            "status": "cloud_and_hardware_deferred",
        },
    }


@pytest.mark.parametrize(
    ("mode", "transport"),
    [("fake", "ssh"), ("live-cloud", "simulated"), ("live-cloud", "ssh")],
)
def test_unsupported_mode_cells_fail_before_any_external_effect(
    mode: str,
    transport: str,
) -> None:
    effects: list[str] = []

    with pytest.raises(TalkModeError, match="^unsupported-talk-mode$"):
        validate_talk_mode(
            mode,
            transport,
            before_keychain=lambda: effects.append("keychain"),
            before_budget=lambda: effects.append("budget"),
            before_audio=lambda: effects.append("audio"),
            before_network=lambda: effects.append("network"),
            before_ssh=lambda: effects.append("ssh"),
        )

    assert effects == []


def test_fake_simulated_defaults_to_core_terminal_toggle() -> None:
    effects: list[str] = []

    selection = validate_talk_mode(
        "fake",
        "simulated",
        before_audio=lambda: effects.append("audio"),
    )

    assert selection.input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert selection.status == "task5_fake_simulated_only"
    assert effects == ["audio"]


def test_task7_fake_ssh_requires_active_deployment_before_ssh_effect() -> None:
    effects: list[str] = []

    selection = validate_talk_mode(
        "fake",
        "ssh",
        reachy_deployment_active=True,
        reachy_input_mode=PttInputMode.REACHY_LOCAL,
        before_ssh=lambda: effects.append("ssh"),
    )

    assert selection.input_mode is PttInputMode.REACHY_LOCAL
    assert selection.status == "reachy_a05_deployment_active"
    assert effects == ["ssh"]


def test_task6_live_cloud_simulated_requires_only_live_gate() -> None:
    effects: list[str] = []

    selection = validate_talk_mode(
        "live-cloud",
        "simulated",
        live_cloud_gate_available=True,
        before_keychain=lambda: effects.append("keychain"),
        before_budget=lambda: effects.append("budget"),
        before_network=lambda: effects.append("network"),
        before_audio=lambda: effects.append("audio"),
        before_ssh=lambda: effects.append("ssh"),
    )

    assert selection.input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert selection.status == "live_cloud_gate_active"
    assert effects == ["keychain", "budget", "network", "audio"]


def test_task7_live_cloud_ssh_requires_live_gate_and_active_deployment() -> None:
    effects: list[str] = []

    with pytest.raises(TalkModeError, match="^unsupported-talk-mode$"):
        validate_talk_mode(
            "live-cloud",
            "ssh",
            reachy_deployment_active=True,
            reachy_input_mode=PttInputMode.REACHY_LOCAL,
            before_keychain=lambda: effects.append("keychain"),
            before_ssh=lambda: effects.append("ssh"),
        )

    assert effects == []

    selection = validate_talk_mode(
        "live-cloud",
        "ssh",
        reachy_deployment_active=True,
        reachy_input_mode=PttInputMode.REACHY_LOCAL,
        live_cloud_gate_available=True,
        before_keychain=lambda: effects.append("keychain"),
        before_budget=lambda: effects.append("budget"),
        before_network=lambda: effects.append("network"),
        before_ssh=lambda: effects.append("ssh"),
    )

    assert selection.input_mode is PttInputMode.REACHY_LOCAL
    assert selection.status == "reachy_a05_deployment_and_live_cloud_gate_active"
    assert effects == ["keychain", "budget", "network", "ssh"]


def test_reachy_a05_runbook_documents_gated_paths_without_completion_claims() -> None:
    runbook = Path("docs/operations/reachy-ptt-a05.md").read_text(encoding="utf-8")
    normalized_runbook = " ".join(runbook.split())

    required_fragments = (
        "Compiled/composed does not mean enabled.",
        "`task5_fake_simulated_only`",
        "`reachy_a05_deployment_active`",
        "`live_cloud_gate_active`",
        "`reachy_a05_deployment_and_live_cloud_gate_active`",
        ".venv/bin/tuntunctl reachy prepare-a05 "
        "--input <owner-private-absolute-prepare-a05.json> --dry-run",
        ".venv/bin/tuntunctl reachy deploy-a05 "
        "--bundle var/hardware/reachy-a05-bundle.zip --dry-run",
        ".venv/bin/tuntunctl reachy remove-a05 --bundle-sha256 <64-hex-bundle-sha256> --dry-run",
        ".venv/bin/tuntunctl reachy decommission-a05 --dry-run",
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl reachy deploy-a05 "
        "--bundle var/hardware/reachy-a05-bundle.zip",
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl talk --mode fake --transport ssh",
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 TUNTUN_ALLOW_LIVE_CLOUD=1 "
        ".venv/bin/tuntunctl talk --mode live-cloud --transport ssh",
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl talk --activation wake "
        "--mode fake --transport ssh",
        "TUNTUN_ALLOW_REACHY_HARDWARE=1 TUNTUN_ALLOW_LIVE_CLOUD=1 "
        ".venv/bin/tuntunctl talk --activation wake --mode live-cloud --transport ssh",
        "`--activation` defaults to `ptt`",
        "Wake activation requires the active deployment to use `reachy_local`",
        "SSH talk follows the active deployment's `ptt_input_mode`.",
        "`accepted` capability with local capture and stop input uses `reachy_local`.",
        "`conditional_mac_key` with `local_input_unavailable` uses `core_terminal_toggle`.",
        "The live-cloud gate may read installed Keychain/database state while evaluating "
        "current resources.",
        "Provider composition, budget reservation, provider network, and turn audio/SSH "
        "effects occur only after mode gates, opt-ins, and interactive owner confirmation "
        "pass.",
        "The current canonical closed runtime package list is `python`, `reachy-mini`, "
        "and `websockets`.",
        "If a separate bundle change expands the closed list, update this runbook and "
        "its contract test in the same integration.",
        "No command in this runbook proves physical completion by itself.",
        "Wake-word and formal Phase 1 acceptance evidence are unavailable from this runbook.",
        "decommission-a05 remains intentionally unavailable beyond dry-run",
    )

    for fragment in required_fragments:
        assert " ".join(fragment.split()) in normalized_runbook
    assert "unavailable until Task 7 hardware commissioning" not in runbook
    assert "unavailable until Tasks 6 and 7" not in runbook


def test_task5_core_fake_path_does_not_import_edge_testing_storage_or_hardware_sdks() -> None:
    forbidden_roots = {
        "tuntun_edge",
        "tuntun_testing",
        "socket",
        "websockets",
        "sqlalchemy",
        "sqlcipher3",
        "reachy2_sdk",
    }
    violations: list[str] = []
    checked = (
        Path("apps/core/src/tuntun_core/cli/commands/talk.py"),
        Path("apps/core/src/tuntun_core/adapters/poc/fake_voice.py"),
        Path("apps/core/src/tuntun_core/adapters/poc/terminal_ptt.py"),
        Path("apps/core/src/tuntun_core/services/poc/session_supervisor.py"),
    )
    for path in checked:
        if not path.exists():
            violations.append(f"{path}:missing")
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            imported: list[str] = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [node.module or ""]
            for name in imported:
                root = name.split(".", 1)[0]
                if root in forbidden_roots:
                    violations.append(f"{path}:{name}")

    assert violations == []


def test_tuntun_testing_remains_optional_not_core_runtime_dependency() -> None:
    pyproject = Path("apps/core/pyproject.toml").read_text(encoding="utf-8")

    runtime_block = pyproject.split("[project.optional-dependencies]", maxsplit=1)[0]

    assert '"tuntun-testing"' not in runtime_block
    assert 'simulation = ["tuntun-testing"]' in pyproject
