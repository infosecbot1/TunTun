import json

from tuntun_core.cli.main import app
from typer.testing import CliRunner


def test_version_command_exercises_the_bootstrap_cli() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout == "0.1.0-beta.1\n"


def test_doctor_preflight_does_not_expose_authority_path_override() -> None:
    result = CliRunner().invoke(app, ["doctor", "preflight", "--help"])

    assert result.exit_code == 0
    assert "--authority" not in result.stdout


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


def test_doctor_preflight_install_without_candidate_emits_one_fail_closed_report() -> None:
    result = CliRunner().invoke(app, ["doctor", "preflight", "--mode", "install"])

    assert result.exit_code == 78
    lines = result.stdout.splitlines()
    assert len(lines) == 1
    report = json.loads(lines[0])
    assert report["ok"] is False
    assert report["checks"] == [
        {
            "check_id": "trusted_owner_target",
            "passed": False,
            "reason": "bootstrap_candidate_unclaimed",
        }
    ]
    assert result.stderr == ""
