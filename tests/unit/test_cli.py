import json
import os
import re
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.cli.commands import recovery as recovery_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.installed_authority import (
    TARGET_KEY_ID,
    TARGET_KEY_PRIVATE_SERVICE,
    TARGET_KEY_PUBLIC_SERVICE,
    MacOSLocalPresenceSigner,
)
from tuntun_core.services.data_lifecycle import recovery as recovery_service
from typer.testing import CliRunner


def _secret_pipe(value: str) -> int:
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, value.encode("utf-8"))
    finally:
        os.close(write_fd)
    return read_fd


def test_version_command_exercises_the_bootstrap_cli() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout == "0.1.0-beta.1\n"


def test_doctor_preflight_exposes_only_installed_modes_and_no_bootstrap_paths() -> None:
    result = CliRunner().invoke(app, ["doctor", "preflight", "--help"])

    assert result.exit_code == 0
    assert "--authority" not in result.stdout
    assert "--candidate-dir" not in result.stdout
    assert "--authorization" not in result.stdout
    assert "--owner-trust" not in result.stdout
    assert "--owner-presence" not in result.stdout


def test_talk_fake_simulated_cli_runs_content_free_loop() -> None:
    result = CliRunner().invoke(app, ["talk", "--mode", "fake", "--transport", "simulated"])

    assert result.exit_code == 0
    assert result.stdout == "turns=1\noutcome=completed\n"
    assert "PRIVATE" not in result.stdout
    assert result.stderr == ""


def test_talk_unsupported_cell_fails_before_effectful_adapters() -> None:
    result = CliRunner().invoke(app, ["talk", "--mode", "live-cloud", "--transport", "simulated"])

    assert result.exit_code == 65
    assert result.stdout == ""
    assert result.stderr == "unsupported-talk-mode\n"


def test_doctor_preflight_install_mode_is_not_registered_on_installed_cli() -> None:
    result = CliRunner().invoke(app, ["doctor", "preflight", "--mode", "install"])

    assert result.exit_code == 2
    assert result.stdout == ""


def test_recovery_command_group_is_registered() -> None:
    recovery = CliRunner().invoke(app, ["recovery", "--help"])

    assert recovery.exit_code == 0
    assert "bootstrap-restore" in recovery.stdout
    assert "requires wiring" not in recovery.stdout


def test_recovery_cli_never_accepts_secret_values_in_process_arguments() -> None:
    help_result = CliRunner().invoke(app, ["recovery", "bootstrap-restore", "--help"])

    assert help_result.exit_code == 0
    for unsafe_option in (
        "--recovery-private-key",
        "--pin",
        "--recovery-code",
        "--passkey-signature-b64",
    ):
        assert re.search(rf"{re.escape(unsafe_option)}(?:[ =]|$)", help_result.stdout) is None
    assert "--recovery-private-key-fd" in help_result.stdout
    assert "--factor-fd" in help_result.stdout


def test_recovery_bootstrap_restore_cli_has_bounded_dry_run_arguments(tmp_path: Path) -> None:
    archive = tmp_path / "backup.ttbk"
    archive.write_bytes(b"synthetic archive")
    archive.chmod(0o600)

    recovery_key = "AGE-SECRET-KEY-1SYNTHETIC"
    recovery_key_fd = _secret_pipe(recovery_key)
    pin = "483920"
    recovery_code = "unused-recovery-code"
    factor_fd = _secret_pipe(
        json.dumps(
            {
                "kind": "pin_recovery_code",
                "pin": pin,
                "recovery_code": recovery_code,
            }
        )
    )
    try:
        result = CliRunner().invoke(
            app,
            [
                "recovery",
                "bootstrap-restore",
                "--archive",
                str(archive),
                "--exact-label",
                "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
                "--recovery-private-key-fd",
                str(recovery_key_fd),
                "--factor-fd",
                str(factor_fd),
                "--dry-run",
            ],
        )
    finally:
        os.close(recovery_key_fd)
        os.close(factor_fd)

    assert result.exit_code == 0
    assert "backup.bootstrap_restore" in result.stdout
    assert "requires wiring" not in result.stdout + result.stderr
    assert recovery_key not in result.stdout + result.stderr
    assert pin not in result.stdout + result.stderr
    assert recovery_code not in result.stdout + result.stderr


def test_recovery_bootstrap_restore_non_dry_run_routes_exact_payload_to_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    class Runtime:
        def bootstrap_restore(self, payload: dict[str, object]) -> dict[str, object]:
            calls.append(payload)
            return {"state": "staged"}

    monkeypatch.setattr(recovery_commands, "build_recovery_cli_runtime", lambda: Runtime())
    archive = tmp_path / "backup.ttbk"
    archive.write_bytes(b"synthetic archive")
    archive.chmod(0o600)

    recovery_key_fd = _secret_pipe("AGE-SECRET-KEY-1SYNTHETIC")
    factor_fd = _secret_pipe(
        json.dumps(
            {
                "kind": "pin_recovery_code",
                "pin": "483920",
                "recovery_code": "unused-recovery-code",
            }
        )
    )
    try:
        result = CliRunner().invoke(
            app,
            [
                "recovery",
                "bootstrap-restore",
                "--archive",
                str(archive),
                "--exact-label",
                "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
                "--recovery-private-key-fd",
                str(recovery_key_fd),
                "--factor-fd",
                str(factor_fd),
            ],
        )
    finally:
        os.close(recovery_key_fd)
        os.close(factor_fd)

    assert result.exit_code == 0
    assert "owner-console-recovery-runtime-unavailable" not in result.stderr
    assert calls == [
        {
            "action": "backup.bootstrap_restore",
            "archive": archive,
            "exact_label": "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
            "factor": {
                "kind": "pin_recovery_code",
                "pin": "483920",
                "recovery_code": "unused-recovery-code",
            },
            "presence": {
                "filevault": True,
                "local_console": True,
                "os_auth": True,
                "ssh": False,
            },
            "recovery_private_key": "AGE-SECRET-KEY-1SYNTHETIC",
        }
    ]


def test_recovery_cli_rejects_standard_streams_as_secret_descriptors(tmp_path: Path) -> None:
    archive = tmp_path / "backup.ttbk"
    archive.write_bytes(b"synthetic archive")
    archive.chmod(0o600)

    result = CliRunner().invoke(
        app,
        [
            "recovery",
            "bootstrap-restore",
            "--archive",
            str(archive),
            "--exact-label",
            "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
            "--recovery-private-key-fd",
            "0",
            "--factor-fd",
            "1",
            "--dry-run",
        ],
    )

    assert result.exit_code == 65
    assert "unsafe-recovery-secret-fd" in result.stderr


def test_recovery_cli_rejects_reusing_the_same_secret_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    class Runtime:
        def bootstrap_restore(self, payload: dict[str, object]) -> object:
            nonlocal called
            called = True
            return payload

    monkeypatch.setattr(recovery_commands, "build_recovery_cli_runtime", lambda: Runtime())
    archive = tmp_path / "backup.ttbk"
    archive.write_bytes(b"synthetic archive")
    archive.chmod(0o600)
    shared_fd = _secret_pipe("AGE-SECRET-KEY-1SYNTHETIC")
    try:
        result = CliRunner().invoke(
            app,
            [
                "recovery",
                "bootstrap-restore",
                "--archive",
                str(archive),
                "--exact-label",
                "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
                "--recovery-private-key-fd",
                str(shared_fd),
                "--factor-fd",
                str(shared_fd),
                "--dry-run",
            ],
        )
    finally:
        os.close(shared_fd)

    assert result.exit_code == 65
    assert result.stderr == "unsafe-recovery-secret-fd\n"
    assert called is False


def test_recovery_secret_descriptor_marks_original_fd_close_on_exec() -> None:
    fd = _secret_pipe("AGE-SECRET-KEY-1SYNTHETIC")
    os.set_inheritable(fd, True)
    try:
        assert recovery_commands._read_secret_descriptor(fd, "recovery-private-key") == (
            "AGE-SECRET-KEY-1SYNTHETIC"
        )
        assert os.get_inheritable(fd) is False
    finally:
        os.close(fd)


def test_production_recovery_cli_runtime_injects_process_file_lock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeSecrets:
        pass

    class FakeBootstrap:
        def __init__(self, **kwargs: object) -> None:
            captured.update(kwargs)

        async def stage(self, request: object) -> object:
            return request

    from tuntun_core.adapters.keychain import macos as macos_keychain

    monkeypatch.setenv(recovery_commands._STATE_ROOT_ENV, str(tmp_path))
    monkeypatch.setattr(macos_keychain, "MacOSKeychainSecretProvider", FakeSecrets)
    monkeypatch.setattr(recovery_service, "RecoveryBootstrap", FakeBootstrap)

    recovery_commands.build_recovery_cli_runtime()

    lock = captured.get("recovery_lock")
    assert type(lock) is recovery_service.FileRecoveryLock
    lease = lock.acquire()
    try:
        with pytest.raises(PermissionError, match="recovery_already_running"):
            recovery_service.FileRecoveryLock(tmp_path / "data" / "owner-recovery.lock").acquire()
    finally:
        lease.release()


def test_recovery_cli_never_leaves_a_non_dry_restore_staged_without_a_factor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    class Runtime:
        def bootstrap_restore(self, payload: dict[str, object]) -> object:
            nonlocal called
            called = True
            return payload

    monkeypatch.setattr(recovery_commands, "build_recovery_cli_runtime", lambda: Runtime())
    archive = tmp_path / "backup.ttbk"
    archive.write_bytes(b"synthetic archive")
    archive.chmod(0o600)
    recovery_key_fd = _secret_pipe("AGE-SECRET-KEY-1SYNTHETIC")
    factor_fd = _secret_pipe(json.dumps({"kind": "none"}))
    try:
        result = CliRunner().invoke(
            app,
            [
                "recovery",
                "bootstrap-restore",
                "--archive",
                str(archive),
                "--exact-label",
                "backup-123456789abc-aaaaaaaaaaaa-bbbbbbbbbbbb",
                "--recovery-private-key-fd",
                str(recovery_key_fd),
                "--factor-fd",
                str(factor_fd),
            ],
        )
    finally:
        os.close(recovery_key_fd)
        os.close(factor_fd)

    assert result.exit_code == 65
    assert result.stderr == "recovery-factor-required\n"
    assert called is False


def test_macos_local_presence_signer_uses_commissioned_keychain_material() -> None:
    private = ec.generate_private_key(ec.SECP256R1())
    private_pem = private.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_der = private.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    class Provider:
        def get(self, service: str, account: str) -> bytes:
            assert account == TARGET_KEY_ID
            if service == TARGET_KEY_PRIVATE_SERVICE:
                return private_pem
            if service == TARGET_KEY_PUBLIC_SERVICE:
                return public_der
            raise RuntimeError("missing key")

    signer = MacOSLocalPresenceSigner(Provider())
    payload = b"target proof payload"

    assert signer.public_key_der(TARGET_KEY_ID) == public_der
    private.public_key().verify(
        signer.sign(TARGET_KEY_ID, payload),
        payload,
        ec.ECDSA(hashes.SHA256()),
    )
