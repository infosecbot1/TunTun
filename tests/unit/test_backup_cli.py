from __future__ import annotations

from pathlib import Path
from uuid import UUID

from tuntun_core.cli.commands import backup as backup_commands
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


def test_backup_cli_non_dry_run_routes_exact_payload_to_runtime(
    tmp_path: Path,
    monkeypatch,
) -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    class Runtime:
        def create(self, payload: dict[str, object]) -> dict[str, object]:
            calls.append(("create", payload))
            return {"state": "available"}

        def list(self, payload: dict[str, object]) -> list[dict[str, object]]:
            calls.append(("list", payload))
            return [{"state": "available"}]

        def verify(self, payload: dict[str, object]) -> dict[str, object]:
            calls.append(("verify", payload))
            return {"integrity_state": "verified"}

        def restore(self, payload: dict[str, object]) -> dict[str, object]:
            calls.append(("restore", payload))
            return {"state": "restored"}

        def recovery_key_create(self, payload: dict[str, object]) -> dict[str, object]:
            calls.append(("recovery_key_create", payload))
            return {"recipient_id": "owner-recovery-v1"}

    monkeypatch.setattr(backup_commands, "build_backup_cli_runtime", lambda: Runtime())
    destination = tmp_path / "backup.ttbk"
    runner = CliRunner()

    commands = (
        [
            "backup",
            "create",
            "--backup-id",
            BACKUP_ID,
            "--recipient-key-id",
            "owner-recovery-v1",
            "--destination",
            str(destination),
        ],
        ["backup", "list"],
        [
            "backup",
            "verify",
            "--backup-id",
            BACKUP_ID,
            "--manifest-sha256",
            MANIFEST_SHA256,
        ],
        [
            "backup",
            "restore",
            "--backup-id",
            BACKUP_ID,
            "--manifest-sha256",
            MANIFEST_SHA256,
        ],
        ["backup", "recovery-key-create", "--recipient-key-id", "owner-recovery-v1"],
    )

    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0
        assert "owner-console-runtime-unavailable" not in result.stderr

    assert [name for name, _ in calls] == [
        "create",
        "list",
        "verify",
        "restore",
        "recovery_key_create",
    ]
    create_payload = calls[0][1]
    assert create_payload["backup_id"] == UUID(BACKUP_ID)
    assert create_payload["destination"] == destination
    assert create_payload["recipient_key_id"] == "owner-recovery-v1"
