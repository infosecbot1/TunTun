import asyncio
import json
import os
import re
from pathlib import Path

import pytest
import tuntun_core.cli.commands.talk as talk_commands
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.reachy.production_ptt import ReachyTalkReadiness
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


def test_talk_live_simulated_requires_explicit_owner_approval_before_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False

    def build_dependencies() -> object:
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "build_live_cloud_dependencies", build_dependencies)

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "simulated"],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "live-cloud-owner-approval-required\n"
    assert constructed is False


def test_talk_live_simulated_runs_real_factory_path_after_all_gates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    loops: list[asyncio.AbstractEventLoop] = []

    dependencies = object()
    wav = tmp_path / "synthetic.wav"
    wav.write_bytes(b"synthetic")

    monkeypatch.setenv("TUNTUN_ALLOW_LIVE_CLOUD", "1")
    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "confirm_live_cloud_disclosure", lambda: True)

    def read_pcm(path: Path) -> bytes:
        calls.append(("wav", path))
        return b"\x00\x00" * 160

    def build_dependencies() -> object:
        calls.append("dependencies")
        return dependencies

    monkeypatch.setattr(
        talk_commands,
        "read_synthetic_pcm16_wav",
        read_pcm,
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        build_dependencies,
    )

    async def run(candidate: object, *, capture_pcm: bytes, turns: int) -> list[PttSessionOutcome]:
        loops.append(asyncio.get_running_loop())
        calls.append(("managed", candidate, capture_pcm, turns))
        return [PttSessionOutcome.COMPLETED for _index in range(turns)]

    monkeypatch.setattr(talk_commands, "run_live_cloud_simulated_managed", run)

    result = CliRunner().invoke(
        app,
        [
            "talk",
            str(wav),
            "--mode",
            "live-cloud",
            "--transport",
            "simulated",
            "--turns",
            "2",
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=2\noutcome=completed\n"
    assert result.stderr == ""
    assert calls == [
        ("wav", wav),
        "dependencies",
        ("managed", dependencies, b"\x00\x00" * 160, 2),
    ]
    assert len(loops) == 1


def test_talk_live_simulated_managed_rejection_preserves_error_mapping(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    dependencies = object()
    wav = tmp_path / "synthetic.wav"
    wav.write_bytes(b"synthetic")

    monkeypatch.setenv("TUNTUN_ALLOW_LIVE_CLOUD", "1")
    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "confirm_live_cloud_disclosure", lambda: True)

    def read_pcm(path: Path) -> bytes:
        calls.append(("wav", path))
        return b"\x00\x00" * 160

    def build_dependencies() -> object:
        calls.append("dependencies")
        return dependencies

    monkeypatch.setattr(
        talk_commands,
        "read_synthetic_pcm16_wav",
        read_pcm,
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        build_dependencies,
    )

    async def reject(
        candidate: object,
        *,
        capture_pcm: bytes,
        turns: int,
    ) -> list[PttSessionOutcome]:
        calls.append(("managed", candidate, capture_pcm, turns))
        raise TypeError("malformed managed result")

    monkeypatch.setattr(talk_commands, "run_live_cloud_simulated_managed", reject)

    result = CliRunner().invoke(
        app,
        ["talk", str(wav), "--mode", "live-cloud", "--transport", "simulated"],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "live-cloud-talk-rejected\n"
    assert calls == [
        ("wav", wav),
        "dependencies",
        ("managed", dependencies, b"\x00\x00" * 160, 1),
    ]


def test_talk_live_ssh_intersects_cloud_and_hardware_gates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    loops: list[asyncio.AbstractEventLoop] = []

    dependencies = object()

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            calls.append("readiness")
            return ReachyTalkReadiness(True, PttInputMode.REACHY_LOCAL)

        async def run_live_cloud_turn(self, _candidate: object) -> PttSessionOutcome:
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_LIVE_CLOUD", "1")
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "confirm_live_cloud_disclosure", lambda: True)
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    def build_dependencies() -> object:
        calls.append("dependencies")
        return dependencies

    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        build_dependencies,
    )

    async def run(candidate: object, *, runtime: object, turns: int) -> list[PttSessionOutcome]:
        loops.append(asyncio.get_running_loop())
        calls.append(("managed", candidate, runtime, turns))
        return [PttSessionOutcome.COMPLETED for _index in range(turns)]

    monkeypatch.setattr(talk_commands, "run_live_cloud_reachy_managed", run)

    result = CliRunner().invoke(
        app,
        [
            "talk",
            "--mode",
            "live-cloud",
            "--transport",
            "ssh",
            "--turns",
            "2",
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=2\noutcome=completed\n"
    assert result.stderr == ""
    assert calls[:2] == ["readiness", "dependencies"]
    managed = calls[2]
    assert type(managed) is tuple
    assert managed[0] == "managed"
    assert managed[1] is dependencies
    assert isinstance(managed[2], Runtime)
    assert managed[3] == 2
    assert len(loops) == 1


def test_talk_live_ssh_managed_rejection_preserves_error_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    dependencies = object()

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            calls.append("readiness")
            return ReachyTalkReadiness(True, PttInputMode.REACHY_LOCAL)

        async def run_live_cloud_turn(self, _candidate: object) -> PttSessionOutcome:
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_LIVE_CLOUD", "1")
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "confirm_live_cloud_disclosure", lambda: True)
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    def build_dependencies() -> object:
        calls.append("dependencies")
        return dependencies

    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        build_dependencies,
    )

    async def reject(candidate: object, *, runtime: object, turns: int) -> list[PttSessionOutcome]:
        calls.append(("managed", candidate, runtime, turns))
        raise TypeError("malformed managed result")

    monkeypatch.setattr(talk_commands, "run_live_cloud_reachy_managed", reject)

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "ssh"],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-talk-rejected\n"
    assert calls[:2] == ["readiness", "dependencies"]
    managed = calls[2]
    assert type(managed) is tuple
    assert managed[0] == "managed"
    assert managed[1] is dependencies
    assert isinstance(managed[2], Runtime)
    assert managed[3] == 1


def test_talk_fake_ssh_runs_real_active_reachy_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            calls.append("readiness")
            return ReachyTalkReadiness(
                deployment_active=True,
                input_mode=PttInputMode.REACHY_LOCAL,
            )

        async def run_fake_turn(self) -> PttSessionOutcome:
            calls.append("run")
            return PttSessionOutcome.COMPLETED

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "fake", "--transport", "ssh", "--turns", "2"],
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=2\noutcome=completed\n"
    assert result.stderr == ""
    assert calls == ["readiness", "run", "run"]


def test_talk_fake_wake_ssh_uses_wake_runtime_without_ptt_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            calls.append("readiness")
            return ReachyTalkReadiness(True, PttInputMode.REACHY_LOCAL)

        async def run_fake_turn(self) -> PttSessionOutcome:
            calls.append("wake.run")
            return PttSessionOutcome.COMPLETED

    def build_wake() -> Runtime:
        calls.append("wake.build")
        return Runtime()

    def forbidden_ptt() -> object:
        raise AssertionError("wake activation must not build the PTT runtime")

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_wake_runtime", build_wake, raising=False)
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", forbidden_ptt)

    result = CliRunner().invoke(
        app,
        [
            "talk",
            "--activation",
            "wake",
            "--mode",
            "fake",
            "--transport",
            "ssh",
            "--turns",
            "2",
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=2\noutcome=completed\n"
    assert result.stderr == ""
    assert calls == ["wake.build", "readiness", "wake.run", "wake.run"]


def test_talk_wake_rejects_simulated_transport_before_runtime_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built = False

    def build_wake() -> object:
        nonlocal built
        built = True
        raise AssertionError

    monkeypatch.setattr(talk_commands, "build_reachy_wake_runtime", build_wake, raising=False)

    result = CliRunner().invoke(
        app,
        ["talk", "--activation", "wake", "--mode", "fake", "--transport", "simulated"],
    )

    assert result.exit_code == 65
    assert result.stdout == ""
    assert result.stderr == "unsupported-talk-mode\n"
    assert built is False


def test_talk_wake_requires_hardware_opt_in_before_runtime_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built = False

    def build_wake() -> object:
        nonlocal built
        built = True
        raise AssertionError

    monkeypatch.setattr(talk_commands, "build_reachy_wake_runtime", build_wake)

    result = CliRunner().invoke(
        app,
        ["talk", "--activation", "wake", "--mode", "fake", "--transport", "ssh"],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-physical-supervision-required\n"
    assert built is False


def test_talk_rejects_unknown_activation_before_any_runtime_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built = False

    def build_runtime() -> object:
        nonlocal built
        built = True
        raise AssertionError

    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", build_runtime)
    monkeypatch.setattr(talk_commands, "build_reachy_wake_runtime", build_runtime)

    result = CliRunner().invoke(
        app,
        ["talk", "--activation", "ambient", "--mode", "fake", "--transport", "ssh"],
    )

    assert result.exit_code == 65
    assert result.stdout == ""
    assert result.stderr == "unsupported-talk-mode\n"
    assert built is False


def test_talk_wake_rejects_nonlocal_deployment_before_turn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ran = False

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            return ReachyTalkReadiness(True, PttInputMode.CORE_TERMINAL_TOGGLE)

        async def run_fake_turn(self) -> PttSessionOutcome:
            nonlocal ran
            ran = True
            return PttSessionOutcome.COMPLETED

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_wake_runtime", Runtime, raising=False)

    result = CliRunner().invoke(
        app,
        ["talk", "--activation", "wake", "--mode", "fake", "--transport", "ssh"],
    )

    assert result.exit_code == 65
    assert result.stdout == ""
    assert result.stderr == "unsupported-talk-mode\n"
    assert ran is False


def test_talk_live_wake_ssh_uses_existing_managed_cloud_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []
    dependencies = object()

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            calls.append("readiness")
            return ReachyTalkReadiness(True, PttInputMode.REACHY_LOCAL)

        async def run_live_cloud_turn(self, _factory: object) -> PttSessionOutcome:
            raise AssertionError("managed boundary owns turn execution")

    runtime = Runtime()
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setenv("TUNTUN_ALLOW_LIVE_CLOUD", "1")
    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", lambda: True)
    monkeypatch.setattr(talk_commands, "confirm_live_cloud_disclosure", lambda: True)
    monkeypatch.setattr(
        talk_commands,
        "build_reachy_wake_runtime",
        lambda: runtime,
        raising=False,
    )
    monkeypatch.setattr(talk_commands, "build_live_cloud_dependencies", lambda: dependencies)

    async def run(
        candidate: object,
        *,
        runtime: object,
        turns: int,
    ) -> list[PttSessionOutcome]:
        calls.append((candidate, runtime, turns))
        return [PttSessionOutcome.COMPLETED]

    monkeypatch.setattr(talk_commands, "run_live_cloud_reachy_managed", run)

    result = CliRunner().invoke(
        app,
        ["talk", "--activation", "wake", "--mode", "live-cloud", "--transport", "ssh"],
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=1\noutcome=completed\n"
    assert result.stderr == ""
    assert calls == ["readiness", (dependencies, runtime, 1)]


@pytest.mark.parametrize(
    "outcome",
    (
        PttSessionOutcome.CANCELLED,
        PttSessionOutcome.PEER_CLOSED,
        PttSessionOutcome.PROTOCOL_REJECTED,
        PttSessionOutcome.CLEANUP_INCOMPLETE,
    ),
)
def test_talk_fake_ssh_single_turn_reports_exact_physical_outcome_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    outcome: PttSessionOutcome,
) -> None:
    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            return ReachyTalkReadiness(
                deployment_active=True,
                input_mode=PttInputMode.REACHY_LOCAL,
            )

        async def run_fake_turn(self) -> PttSessionOutcome:
            return outcome

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    result = CliRunner().invoke(app, ["talk", "--mode", "fake", "--transport", "ssh"])

    assert result.exit_code == 70
    assert result.stdout == f"turns=1\noutcome={outcome.value}\n"
    assert result.stderr == ""


def test_talk_fake_ssh_multiple_turns_report_per_outcome_counts_and_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outcomes = [
        PttSessionOutcome.COMPLETED,
        PttSessionOutcome.CANCELLED,
        PttSessionOutcome.PEER_CLOSED,
    ]

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            return ReachyTalkReadiness(
                deployment_active=True,
                input_mode=PttInputMode.REACHY_LOCAL,
            )

        async def run_fake_turn(self) -> PttSessionOutcome:
            return outcomes.pop(0)

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "fake", "--transport", "ssh", "--turns", "3"],
    )

    assert result.exit_code == 70
    assert result.stdout == (
        "turns=3\noutcome=mixed\noutcome_completed=1\noutcome_cancelled=1\noutcome_peer_closed=1\n"
    )
    assert result.stderr == ""


def test_talk_fake_ssh_requires_exact_physical_opt_in_before_runtime_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False

    def build_runtime() -> object:
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", build_runtime)

    result = CliRunner().invoke(app, ["talk", "--mode", "fake", "--transport", "ssh"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-physical-supervision-required\n"
    assert constructed is False


def test_talk_fake_ssh_rejects_inactive_state_without_starting_turn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ran = False

    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            return ReachyTalkReadiness(
                deployment_active=False,
                input_mode=None,
            )

        async def run_fake_turn(self) -> PttSessionOutcome:
            nonlocal ran
            ran = True
            return PttSessionOutcome.COMPLETED

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    result = CliRunner().invoke(app, ["talk", "--mode", "fake", "--transport", "ssh"])

    assert result.exit_code == 65
    assert result.stdout == ""
    assert result.stderr == "unsupported-talk-mode\n"
    assert ran is False


def test_talk_fake_ssh_rejects_non_contract_outcome_without_partial_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Runtime:
        def readiness(self) -> ReachyTalkReadiness:
            return ReachyTalkReadiness(
                deployment_active=True,
                input_mode=PttInputMode.REACHY_LOCAL,
            )

        async def run_fake_turn(self) -> object:
            return "completed"

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(talk_commands, "build_reachy_talk_runtime", Runtime)

    result = CliRunner().invoke(app, ["talk", "--mode", "fake", "--transport", "ssh"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-talk-rejected\n"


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
    from tuntun_core.adapters.sqlcipher import fresh_mac_restore

    def forbid_restore_sql(*args: object, **kwargs: object) -> None:
        raise AssertionError("construction must not open a restore SQL scope")

    monkeypatch.setenv(recovery_commands._STATE_ROOT_ENV, str(tmp_path))
    monkeypatch.setattr(macos_keychain, "MacOSKeychainSecretProvider", FakeSecrets)
    monkeypatch.setattr(recovery_service, "RecoveryBootstrap", FakeBootstrap)
    monkeypatch.setattr(fresh_mac_restore, "create_sqlcipher_engine", forbid_restore_sql)

    recovery_commands.build_recovery_cli_runtime()

    from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary

    switcher = captured["switcher"]
    assert type(switcher) is recovery_service.KeychainRestoreSwitcher
    assert type(switcher._restore_boundary) is SqlCipherFreshMacRestoreBoundary
    assert switcher._database_path == tmp_path / "data" / "tuntun.db"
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
        def exists(self, service: str, account: str) -> bool:
            assert account == TARGET_KEY_ID
            return service in {TARGET_KEY_PRIVATE_SERVICE, TARGET_KEY_PUBLIC_SERVICE}

        def get(self, service: str, account: str) -> bytes:
            assert account == TARGET_KEY_ID
            if service == TARGET_KEY_PRIVATE_SERVICE:
                return private_pem
            if service == TARGET_KEY_PUBLIC_SERVICE:
                return public_der
            raise RuntimeError("missing key")

        def set(self, service: str, account: str, value: bytes) -> None:
            raise AssertionError((service, account, value))

    signer = MacOSLocalPresenceSigner(Provider())
    payload = b"target proof payload"

    assert signer.public_key_der(TARGET_KEY_ID) == public_der
    private.public_key().verify(
        signer.sign(TARGET_KEY_ID, payload),
        payload,
        ec.ECDSA(hashes.SHA256()),
    )
