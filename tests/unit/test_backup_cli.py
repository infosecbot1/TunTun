from __future__ import annotations

from pathlib import Path

from tuntun_core.cli.main import app
from typer.testing import CliRunner

BACKUP_ID = "12345678-1234-5678-9234-567812345678"
MANIFEST_SHA256 = "0" * 64


def test_backup_command_group_is_registered() -> None:
    result = CliRunner().invoke(app, ["backup", "--help"])

    assert result.exit_code == 0
    for command in ("create", "list", "verify", "restore"):
        assert command in result.stdout
    assert "requires wiring" not in result.stdout


def test_backup_cli_commands_validate_bounded_arguments_without_exit_2_stubs(
    tmp_path: Path,
) -> None:
    runner = CliRunner()
    destination = tmp_path / "backup.ttbk"

    create = runner.invoke(
        app,
        [
            "backup",
            "create",
            "--backup-id",
            BACKUP_ID,
            "--recipient-key-id",
            "owner-recovery-v1",
            "--destination",
            str(destination),
            "--dry-run",
        ],
    )
    listing = runner.invoke(app, ["backup", "list", "--dry-run"])
    verify = runner.invoke(
        app,
        [
            "backup",
            "verify",
            "--backup-id",
            BACKUP_ID,
            "--manifest-sha256",
            MANIFEST_SHA256,
            "--dry-run",
        ],
    )
    restore = runner.invoke(
        app,
        [
            "backup",
            "restore",
            "--backup-id",
            BACKUP_ID,
            "--manifest-sha256",
            MANIFEST_SHA256,
            "--dry-run",
        ],
    )

    for result in (create, listing, verify, restore):
        assert result.exit_code == 0
        assert "requires wiring" not in result.stdout + result.stderr
    assert str(destination) in create.stdout
    assert "backup.restore" in restore.stdout


def test_backup_cli_rejects_unsafe_paths_before_effectful_runtime() -> None:
    result = CliRunner().invoke(
        app,
        [
            "backup",
            "create",
            "--backup-id",
            BACKUP_ID,
            "--recipient-key-id",
            "owner-recovery-v1",
            "--destination",
            "relative.ttbk",
            "--dry-run",
        ],
    )

    assert result.exit_code == 65
    assert "unsafe-backup-path" in result.stderr
