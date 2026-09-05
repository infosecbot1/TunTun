from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.cli.commands import doctor
from tuntun_core.cli.main import app
from typer.testing import CliRunner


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


def test_recovery_bootstrap_restore_cli_has_bounded_dry_run_arguments(tmp_path: Path) -> None:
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
            "backup-freshmac-0001",
            "--recovery-private-key",
            "AGE-SECRET-KEY-1SYNTHETIC",
            "--local-console",
            "--filevault",
            "--os-auth",
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    assert "backup.bootstrap_restore" in result.stdout
    assert "requires wiring" not in result.stdout + result.stderr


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
            assert account == doctor._MacOSLocalPresenceSigner.KEY_ID
            if service == doctor.TARGET_KEY_PRIVATE_SERVICE:
                return private_pem
            if service == doctor.TARGET_KEY_PUBLIC_SERVICE:
                return public_der
            raise RuntimeError("missing key")

    signer = doctor._MacOSLocalPresenceSigner(Provider())
    payload = b"target proof payload"

    assert signer.public_key_der(doctor._MacOSLocalPresenceSigner.KEY_ID) == public_der
    private.public_key().verify(
        signer.sign(doctor._MacOSLocalPresenceSigner.KEY_ID, payload),
        payload,
        ec.ECDSA(hashes.SHA256()),
    )
