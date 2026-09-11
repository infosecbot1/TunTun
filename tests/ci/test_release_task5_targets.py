from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path

import pytest

from scripts.release_command_specs import (
    REQUIRED_RELEASE_COMMAND_SPECS,
    release_command_spec_by_name,
)

ROOT = Path(__file__).resolve().parents[2]


def _make_target_body(name: str) -> str:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}:\n(?P<body>(?:\t.*\n)+)", text, re.MULTILINE)
    assert match is not None, name
    return match.group("body")


def _phase1_ceremony_e_python_scripts() -> list[Path]:
    plan_path = ROOT / "docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md"
    text = plan_path.read_text(encoding="utf-8")
    start = text.index("### Ceremony E:")
    end = text.index("Expected:", start)
    scripts: list[Path] = []
    for line in text[start:end].splitlines():
        if "uv run python scripts/assemble_release.py" not in line:
            continue
        tokens = shlex.split(line)
        python_index = tokens.index("python")
        scripts.append(Path(tokens[python_index + 1]))
    return scripts


def _script_has_argparse_cli(path: Path) -> bool:
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"), filename=path.as_posix())
    has_main = any(isinstance(node, ast.FunctionDef) and node.name == "main" for node in tree.body)
    has_main_guard = any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and ast.unparse(node.test) == "__name__ == '__main__'"
        for node in tree.body
    )
    imports_argparse = any(
        isinstance(node, ast.Import)
        and any(alias.name == "argparse" for alias in node.names)
        or isinstance(node, ast.ImportFrom)
        and node.module == "argparse"
        for node in tree.body
    )
    return has_main and has_main_guard and imports_argparse


def _make_targets(text: str) -> dict[str, dict[str, tuple[str, ...]]]:
    targets: dict[str, dict[str, tuple[str, ...]]] = {}
    current: tuple[str, ...] = ()
    for line in text.splitlines():
        if line.startswith("\t"):
            recipe = line[1:]
            for target in current:
                targets[target]["recipe"] = (*targets[target]["recipe"], recipe)
            continue
        current = ()
        match = re.match(r"^(?P<targets>[A-Za-z0-9_.%/+ -]+):(?P<prereqs>.*)$", line)
        if match is None:
            continue
        names = tuple(name for name in match.group("targets").split() if name != ".PHONY")
        prereqs = tuple(
            item
            for item in match.group("prereqs").split()
            if item != "|" and not item.startswith("$")
        )
        for name in names:
            targets[name] = {"prereqs": prereqs, "recipe": ()}
        current = names
    return targets


def _reachable_targets(
    targets: dict[str, dict[str, tuple[str, ...]]],
    start: str,
) -> set[str]:
    seen: set[str] = set()
    pending = [start]
    while pending:
        target = pending.pop()
        if target in seen:
            continue
        seen.add(target)
        pending.extend(
            prereq
            for prereq in targets.get(target, {}).get("prereqs", ())
            if prereq in targets and prereq not in seen
        )
    return seen


def _assert_public_release_alias_is_guarded(text: str) -> None:
    targets = _make_targets(text)
    public = targets["qualify-release-artifacts"]
    owner_local = targets["owner-local-qualify-release-artifacts"]
    reachable = _reachable_targets(targets, "qualify-release-artifacts")

    assert public["prereqs"] == ("owner-local-qualify-release-artifacts",)
    assert public["recipe"] == ()
    assert "owner-local-qualify-release-artifacts" in reachable
    assert "build-hosted-release-artifacts" not in reachable

    owner_recipe = "\n".join(owner_local["recipe"])
    assert "scripts/run_release_ceremony.py qualify" in owner_recipe
    assert "TUNTUN_RELEASE_PHYSICAL_CEREMONY" in owner_recipe
    for target in reachable:
        body = "\n".join(targets[target]["recipe"])
        assert "dist/hosted-release" not in body, target
        assert "build-hosted-release-artifacts" not in body, target
        if "scripts/run_release_ceremony.py qualify" in body:
            assert "TUNTUN_RELEASE_PHYSICAL_CEREMONY" in body, target


def test_release_make_targets_run_production_ceremony_not_pytest_only() -> None:
    qualify = _make_target_body("owner-local-qualify-release-artifacts")
    verify = _make_target_body("verify-release-evidence")

    assert "TUNTUN_RELEASE_PHYSICAL_CEREMONY" in qualify
    assert "scripts/run_release_ceremony.py qualify" in qualify
    assert "dist/release-candidate" in qualify
    assert "uv run pytest" not in qualify
    assert "scripts/run_release_ceremony.py verify" in verify
    assert "dist/release-candidate" in verify
    assert "uv run pytest" not in verify


def test_documented_ceremony_e_assembler_command_points_to_real_cli() -> None:
    scripts = _phase1_ceremony_e_python_scripts()

    assert scripts == [Path("scripts/assemble_release.py")]
    for script in scripts:
        assert (ROOT / script).is_file()
        assert _script_has_argparse_cli(script), script


def test_public_qualify_release_alias_routes_only_to_guarded_owner_local_ceremony() -> None:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")

    _assert_public_release_alias_is_guarded(text)


@pytest.mark.parametrize(
    "mutation",
    (
        "alias_to_hosted",
        "alias_transitively_reaches_hosted",
        "alias_directly_runs_ungated_physical_recipe",
        "owner_local_loses_physical_gate",
    ),
)
def test_public_qualify_release_alias_rejects_hosted_or_ungated_paths(mutation: str) -> None:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    if mutation == "alias_to_hosted":
        text = text.replace(
            "qualify-release-artifacts: owner-local-qualify-release-artifacts",
            "qualify-release-artifacts: build-hosted-release-artifacts",
        )
    elif mutation == "alias_transitively_reaches_hosted":
        text = text.replace(
            "qualify-release-artifacts: owner-local-qualify-release-artifacts",
            (
                "qualify-release-artifacts: owner-local-qualify-release-artifacts "
                "build-hosted-release-artifacts"
            ),
        )
    elif mutation == "alias_directly_runs_ungated_physical_recipe":
        text = text.replace(
            "qualify-release-artifacts: owner-local-qualify-release-artifacts",
            (
                "qualify-release-artifacts:\n"
                "\tuv run python scripts/run_release_ceremony.py qualify --root ."
            ),
        )
    else:
        text = re.sub(
            r"\n\t@test \"\$\$\{TUNTUN_RELEASE_PHYSICAL_CEREMONY:-\}\"[^\n]+",
            "",
            text,
            count=1,
        )

    with pytest.raises(AssertionError):
        _assert_public_release_alias_is_guarded(text)


def test_hosted_release_make_target_never_runs_production_ceremony() -> None:
    hosted = _make_target_body("build-hosted-release-artifacts")

    assert "dist/hosted-release" in hosted
    assert "scripts/run_release_ceremony.py qualify" not in hosted
    assert "qualify-release-artifacts" not in hosted
    assert "owner-local-qualify-release-artifacts" not in hosted
    assert "TUNTUN_RELEASE_PHYSICAL_CEREMONY" not in hosted
    assert "TUNTUN_RELEASE_LAN_SCANNER_IDENTITY" not in hosted
    assert "TUNTUN_RELEASE_OUTER_SCANNER_IDENTITY" not in hosted
    assert "TUNTUN_RELEASE_LAN_SCAN_TARGET" not in hosted
    assert "TUNTUN_RELEASE_OUTER_SCAN_TARGET" not in hosted
    assert "TUNTUN_ALLOW_REACHY_HARDWARE" not in hosted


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

    for spec in REQUIRED_RELEASE_COMMAND_SPECS:
        assert f"scripts/release_command_specs.py run {spec.name}" in security_targets
    assert "scripts/scan_network_surface.py" in security_targets
    assert "uv run pytest tests/property" in security_targets


def test_release_command_specs_pin_exact_argv_and_output_bindings() -> None:
    specs = release_command_spec_by_name()

    assert specs["security-gate"].argv == (
        "uv",
        "run",
        "python",
        "scripts/security_gate.py",
        "--policy",
        "security/policy-v1.yaml",
        "--schema",
        "security/policy-v1.schema.json",
        "--findings",
        "var/security/findings.json",
        "--flows",
        "var/security/observed-flows.json",
        "--candidate-binding",
        "dist/release-candidate/security/evidence/candidate-binding.json",
    )
    assert specs["openapi-client-drift"].argv == (
        "sh",
        "scripts/generate_openapi_client.sh",
    )
    assert specs["bandit"].argv == (
        "uv",
        "run",
        "bandit",
        "-r",
        "apps",
        "packages",
        "scripts",
        "tests",
    )
    assert specs["semgrep"].argv == ("uv", "run", "semgrep", "scan", "--config", "auto", "--error")
    assert specs["cyclonedx-py"].argv == (
        "uv",
        "run",
        "cyclonedx-py",
        "environment",
        "--output-file",
        "dist/release-candidate/security/python-sbom.cdx.json",
    )
    assert specs["cyclonedx-py"].output_paths == (
        "dist/release-candidate/security/python-sbom.cdx.json",
    )
    assert specs["pnpm-licenses"].argv == ("pnpm", "licenses", "list", "--json")
    assert specs["pnpm-licenses"].stdout_path == (
        "dist/release-candidate/security/npm-licenses.json"
    )
