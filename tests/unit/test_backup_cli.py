from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import typer
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.cli.commands import backup as backup_commands
from tuntun_core.cli.commands import recovery as recovery_commands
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


def _read_recovery_factor_descriptor(tmp_path: Path, payload: dict[str, object]) -> object:
    descriptor_path = tmp_path / "factor.json"
    descriptor_path.write_text(json.dumps(payload), encoding="utf-8")
    descriptor_path.chmod(0o600)
    descriptor = os.open(descriptor_path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
    try:
        return recovery_commands._factor_from_descriptor(descriptor)
    finally:
        os.close(descriptor)


def test_recovery_cli_accepts_production_webauthn_passkey_factor_descriptor(
    tmp_path: Path,
) -> None:
    payload = {
        "kind": "passkey",
        "credential_id": "Y3JlZGVudGlhbA==",
        "assertion": {
            "credential_id_b64": "Y3JlZGVudGlhbA==",
            "client_data_json_b64": "Y2xpZW50",
            "authenticator_data_b64": "YXV0aA==",
            "signature_b64": "c2ln",
            "user_handle_b64": "dXNlcg==",
        },
    }

    factor = _read_recovery_factor_descriptor(tmp_path, payload)

    assert factor == payload


def test_recovery_cli_rejects_legacy_static_passkey_factor_descriptor(
    tmp_path: Path,
) -> None:
    with pytest.raises(typer.Exit) as exc:
        _read_recovery_factor_descriptor(
            tmp_path,
            {
                "kind": "passkey",
                "credential_id": "restored-passkey",
                "challenge": "restore-challenge-v1",
                "signature_b64": "c2ln",
            },
        )

    assert exc.value.exit_code == 65


def test_production_backup_cli_recovery_key_create_fails_closed_without_signed_presence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []

    class Service:
        async def create_recovery_recipient(self, *args: object) -> object:
            calls.append(args)
            return object()

    binding = ActionBinding(
        household_id=uuid4(),
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="backup.recovery_key.create",
        resource_type="backup",
        resource_id=None,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="backup-cli-test-v1",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=uuid4(),
    )
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=datetime(2026, 9, 7, tzinfo=UTC),
    )
    monkeypatch.setattr(backup_commands, "_auth_context", lambda: auth)
    runtime = backup_commands._ProductionBackupCliRuntime(
        catalog=object(),
        service=Service(),
        secrets=object(),
    )

    with pytest.raises(PermissionError, match="backup_owner_presence_receipt_unavailable"):
        runtime.recovery_key_create({"recipient_key_id": "owner-recovery-v1"})

    assert calls == []


def test_production_backup_cli_recovery_key_create_issues_local_presence_and_calls_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, object]] = []
    binding = ActionBinding(
        household_id=uuid4(),
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="backup.recovery_key.create",
        resource_type="backup",
        resource_id=None,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="backup-cli-test-v1",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=uuid4(),
    )
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=datetime(2026, 9, 7, tzinfo=UTC),
    )

    class Console:
        def observe(self) -> str:
            calls.append(("observe", None))
            return "local-console"

    class Presence:
        async def issue(self, console: object, supplied_binding: ActionBinding) -> object:
            calls.append(("issue", console))
            assert supplied_binding == binding
            return "signed-local-presence"

    class Service:
        async def create_recovery_recipient(
            self,
            command: object,
            supplied_auth: AuthContext,
            presence_receipt: object,
        ) -> object:
            calls.append(("create_recovery_recipient", presence_receipt))
            assert supplied_auth == auth
            return {"recipient_id": "owner-recovery-v1"}

    monkeypatch.setattr(backup_commands, "_auth_context", lambda: auth)
    runtime = backup_commands._ProductionBackupCliRuntime(
        catalog=object(),
        service=Service(),
        secrets=object(),
        local_presence=Presence(),
        local_console=Console(),
    )

    result = runtime.recovery_key_create({"recipient_key_id": "owner-recovery-v1"})

    assert result == {"recipient_id": "owner-recovery-v1"}
    assert calls == [
        ("observe", None),
        ("issue", "local-console"),
        ("create_recovery_recipient", "signed-local-presence"),
    ]
