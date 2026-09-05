from __future__ import annotations

import json
import zipfile
from io import BytesIO
from pathlib import Path

from tuntun_core.cli.main import app
from typer.testing import CliRunner

from scripts.build_reachy_a05_bundle import build_reachy_a05_bundle


def _wheel_bytes(distribution: str) -> bytes:
    output = BytesIO()
    wheel_metadata = (
        b"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    )
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
    return output.getvalue()


def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    contracts.write_bytes(_wheel_bytes("tuntun_contracts"))
    edge.write_bytes(_wheel_bytes("tuntun_edge"))
    return contracts, edge


def _write_bundle(tmp_path: Path) -> tuple[Path, str]:
    contracts, edge = _write_project_wheels(tmp_path)
    built = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable="/venvs/apps_venv/bin/python3",
        source_commit="a" * 40,
        capability_report_sha256="c" * 64,
        commissioning_state_sha256="d" * 64,
        runtime_inventory_sha256="e" * 64,
        dispatcher_sha256="f" * 64,
    )
    bundle = tmp_path / "reachy-a05-bundle.zip"
    bundle.write_bytes(built.archive_bytes)
    Path(str(bundle) + ".json").write_text(
        json.dumps(built.descriptor.model_dump(mode="python"), sort_keys=True),
        encoding="utf-8",
    )
    return bundle, built.bundle_sha256


def test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim(
    tmp_path: Path,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 0
    assert result.stdout == f"bundle_sha256={bundle_sha256}\nphysical_deploy=not_run\n"
    assert result.stderr == ""


def test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch(
    tmp_path: Path,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    descriptor_path = Path(str(bundle) + ".json")
    descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
    descriptor["archive_sha256"] = "0" * 64
    descriptor_path.write_text(json.dumps(descriptor, sort_keys=True), encoding="utf-8")

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_deploy_a05_without_dry_run_refuses_to_claim_physical_work() -> None:
    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", "missing.zip"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-physical-supervision-required\n"


def test_reachy_remove_and_decommission_dry_runs_remain_non_effectful() -> None:
    digest = "a" * 64
    runner = CliRunner()

    removal = runner.invoke(
        app,
        ["reachy", "remove-a05", "--bundle-sha256", digest, "--dry-run"],
    )
    decommission = runner.invoke(app, ["reachy", "decommission-a05", "--dry-run"])

    assert removal.exit_code == 0
    assert removal.stdout == f"bundle_sha256={digest}\nphysical_removal=not_run\n"
    assert removal.stderr == ""
    assert decommission.exit_code == 0
    assert decommission.stdout == "physical_decommission=not_run\n"
    assert decommission.stderr == ""
