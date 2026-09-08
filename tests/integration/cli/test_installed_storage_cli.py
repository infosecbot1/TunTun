from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout
from typer.testing import CliRunner

KEY = bytes(range(32))
FREE_BYTES = 1_073_741_824
ROOT = Path(__file__).resolve().parents[3]


def test_installed_tuntunctl_storage_help_works_without_evals_or_bootstrap_container(
    tmp_path: Path,
) -> None:
    (tmp_path / "sitecustomize.py").write_text(
        textwrap.dedent(
            """
            import importlib.abc
            import sys

            class BlockRepoOnly(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname == "evals" or fullname.startswith("evals."):
                        raise ModuleNotFoundError("blocked repo-local evals")
                    if fullname == "tuntun_core.bootstrap.container":
                        raise ModuleNotFoundError("blocked bootstrap container")
                    return None

            sys.meta_path.insert(0, BlockRepoOnly())
            """
        ),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (
            str(tmp_path),
            str(ROOT / "apps/core/src"),
            str(ROOT / "packages/contracts/src"),
        )
    )
    env["PYTHONNOUSERSITE"] = "1"
    env.pop("PYTHONHOME", None)
    entrypoint = Path(sys.executable).with_name("tuntunctl")

    completed = subprocess.run(
        [str(entrypoint), "storage", "--help"],
        check=False,
        capture_output=True,
        cwd=tmp_path,
        env=env,
        text=True,
        timeout=30,
    )

    assert completed.returncode == 0, completed.stderr
    assert "clean-preflight" in completed.stdout
    assert "installed-preflight" in completed.stdout
    assert "verify-migration-graph" in completed.stdout


def _storage_layout(monkeypatch: pytest.MonkeyPatch, home: Path) -> ReleaseLayout:
    layout = ReleaseLayout.for_home(home)
    layout.ensure_owner_only_roots()
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(
        storage_commands.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=FREE_BYTES),
    )
    return layout


def test_storage_clean_preflight_cli_reports_owner_roots_and_free_space(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _storage_layout(monkeypatch, tmp_path)

    result = CliRunner().invoke(app, ["storage", "clean-preflight", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "free_bytes": FREE_BYTES,
        "owner_roots": True,
    }


def test_storage_installed_preflight_cli_reports_roots_database_and_free_space(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    upgrade_encrypted(layout.database, KEY, backup=None)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key_for_preflight", lambda: KEY)

    result = CliRunner().invoke(app, ["storage", "installed-preflight", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "database_access": True,
        "free_bytes": FREE_BYTES,
        "owner_roots": True,
    }
