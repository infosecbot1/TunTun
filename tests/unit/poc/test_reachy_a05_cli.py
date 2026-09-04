from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tuntun_core.adapters.reachy.deploy_a05 import ReachyA05BundleDescriptor
from tuntun_core.cli.main import app
from typer.testing import CliRunner


def test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "reachy-a05-bundle.zip"
    bundle.write_bytes(b"synthetic bundle")
    bundle_sha256 = hashlib.sha256(bundle.read_bytes()).hexdigest()
    descriptor = ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "bundle_sha256": bundle_sha256,
            "source_commit": "a" * 40,
            "capability_report_sha256": "c" * 64,
            "commissioning_state_sha256": "d" * 64,
            "runtime_inventory_sha256": "e" * 64,
            "dispatcher_sha256": "f" * 64,
            "artifact_bytes_sha256": "1" * 64,
            "stage_payload": {
                "bundle_sha256": bundle_sha256,
                "artifacts": [
                    {
                        "path": "manifest.json",
                        "size": 2,
                        "sha256": "2" * 64,
                        "executable": False,
                    }
                ],
            },
        }
    )
    Path(str(bundle) + ".json").write_text(
        json.dumps(descriptor.model_dump(mode="python"), sort_keys=True),
        encoding="utf-8",
    )

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 0
    assert result.stdout == f"bundle_sha256={bundle_sha256}\nphysical_deploy=not_run\n"
    assert result.stderr == ""


def test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "reachy-a05-bundle.zip"
    bundle.write_bytes(b"synthetic bundle")
    descriptor = ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "bundle_sha256": "b" * 64,
            "source_commit": "a" * 40,
            "capability_report_sha256": "c" * 64,
            "commissioning_state_sha256": "d" * 64,
            "runtime_inventory_sha256": "e" * 64,
            "dispatcher_sha256": "f" * 64,
            "artifact_bytes_sha256": "1" * 64,
            "stage_payload": {
                "bundle_sha256": "b" * 64,
                "artifacts": [
                    {
                        "path": "manifest.json",
                        "size": 2,
                        "sha256": "2" * 64,
                        "executable": False,
                    }
                ],
            },
        }
    )
    Path(str(bundle) + ".json").write_text(
        json.dumps(descriptor.model_dump(mode="python"), sort_keys=True),
        encoding="utf-8",
    )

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
